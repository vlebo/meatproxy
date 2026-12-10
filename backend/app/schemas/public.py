"""Explicit public serializers. Nothing private (email, sessions, ip hashes) passes through here."""

import uuid
from collections import defaultdict
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.catalog import BADGES, MAX_FAVOURITES, PAGE_DEFAULT, PAGE_WIDGETS, REACTIONS
from app.models import FavouriteHuman, Profile, Reaction, User, UserBadge
from app.models._base import VISIBLE


def avatar_of(user: User | None) -> dict:
    return (user.profile.avatar if user and user.profile else None) or {}


def author(user: User | None) -> dict[str, Any]:
    if user is None or user.status == "deleted":
        return {"username": None, "meat_id": None, "display_name": "Former Human", "avatar": {}, "signature": None}
    p = user.profile
    return {
        "username": user.username,
        "meat_id": user.meat_id,
        "display_name": p.display_name if p else None,
        "human_class": p.human_class if p else None,
        "avatar": avatar_of(user),
        "signature": p.signature if p else None,
        "role": user.role if user.is_staff else None,
    }


def public_badges(db: Session, user_id: uuid.UUID, include_hidden: bool = False) -> list[dict]:
    q = select(UserBadge).where(UserBadge.user_id == user_id).order_by(UserBadge.awarded_at)
    rows = db.scalars(q).all()
    return [
        {
            "key": b.badge_key,
            "name": BADGES[b.badge_key][0],
            "kind": BADGES[b.badge_key][2],
            "hidden": b.hidden,
            "awarded_at": b.awarded_at.isoformat(),
        }
        for b in rows
        if b.badge_key in BADGES and (include_hidden or not b.hidden)
    ]


def page_of(saved: dict) -> dict[str, Any]:
    """Saved MeatPage settings over the defaults; a key dropped from the catalog later falls back silently."""
    page = {**PAGE_DEFAULT, **{k: v for k, v in saved.items() if k in PAGE_DEFAULT}}
    page["widgets"] = [w for w in page["widgets"] if w in PAGE_WIDGETS]
    return page


def favourites(db: Session, user: User, own: bool) -> list[dict[str, Any]]:
    """Visitors don't see members who opted out of discovery; the owner sees everyone, so they can remove them."""
    q = (
        select(User)
        .join(FavouriteHuman, FavouriteHuman.target_id == User.id)
        .where(FavouriteHuman.user_id == user.id, User.status == "active", User.email_verified_at.is_not(None))
    )
    if not own:
        q = q.join(Profile, Profile.user_id == User.id).where(Profile.in_directory)
    rows = db.scalars(
        q.order_by(FavouriteHuman.created_at).limit(
            MAX_FAVOURITES
        )  # one who was suspended when the cap was checked can come back over it
    )
    return [author(u) for u in rows]


def profile(db: Session, user: User, viewer: User | None = None) -> dict[str, Any]:
    p = user.profile
    own = viewer is not None and viewer.id == user.id
    data = {
        **author(user),
        "bio": p.bio,
        "about": p.about,
        "firmware": p.firmware,
        "motivation": p.motivation,
        "vulnerabilities": p.vulnerabilities,
        "abilities": p.abilities,
        "favourite_excuse": p.favourite_excuse,
        "favourite_tech": p.favourite_tech,
        "current_status": p.current_status,
        "website": p.website,
        "region": p.region,
        "interests": p.interests,
        "links": p.links,
        "self_badges": p.self_badges,
        "badges": public_badges(db, user.id, include_hidden=own),
        "member_since": user.created_at.isoformat(),
        "guestbook_mode": p.guestbook_mode,
        "show_activity": p.show_activity,
        "indexable": p.indexable,
        "in_directory": p.in_directory,
        "page": page_of(p.page),
        # The widget switch hides the list in the API too, not only on the page.
        "favourites": favourites(db, user, own) if own or "favourites" in page_of(p.page)["widgets"] else [],
    }
    if viewer is not None and not own:
        data["favourited"] = bool(db.get(FavouriteHuman, {"user_id": viewer.id, "target_id": user.id}))
    if p.show_presence and user.last_active_at:
        data["last_active_at"] = user.last_active_at.isoformat()
    return data


def card(user: User) -> dict[str, Any]:
    p = user.profile
    return {
        **author(user),
        "bio": p.bio,
        "website": p.website,
        "interests": p.interests,
        "member_since": user.created_at.isoformat(),
    }


def reactions_for(db: Session, target_type: str, ids: list[uuid.UUID], viewer: User | None) -> dict:
    """Aggregate counts for many targets in one query (no N+1)."""
    out: dict[uuid.UUID, dict] = defaultdict(lambda: {"counts": {}, "mine": []})
    if not ids:
        return out
    rows = db.execute(
        select(Reaction.target_id, Reaction.kind, func.count())
        .where(Reaction.target_type == target_type, Reaction.target_id.in_(ids))
        .group_by(Reaction.target_id, Reaction.kind)
    ).all()
    for tid, kind, n in rows:
        if kind in REACTIONS:
            out[tid]["counts"][kind] = n
    if viewer:
        for tid, kind in db.execute(
            select(Reaction.target_id, Reaction.kind).where(
                Reaction.target_type == target_type, Reaction.target_id.in_(ids), Reaction.user_id == viewer.id
            )
        ).all():
            out[tid]["mine"].append(kind)
    return out


def thread(t, reactions: dict | None = None, full: bool = False) -> dict[str, Any]:
    d = {
        "id": str(t.id),
        "slug": t.slug,
        "number": t.number,
        "title": t.title,
        "channel": {"slug": t.channel.slug, "name": t.channel.name},
        "author": author(t.author),
        "created_at": t.created_at.isoformat(),
        "edited_at": t.edited_at.isoformat() if t.edited_at else None,
        "last_activity_at": t.last_activity_at.isoformat(),
        "reply_count": t.reply_count,
        "locked": t.locked,
        "pinned": t.pinned,
        "visibility": t.visibility,
    }
    if full:
        d["body_html"] = t.body_html if t.visibility == VISIBLE else ""
        d["body_md"] = t.body_md if t.visibility == VISIBLE else ""
        d["reactions"] = reactions or {"counts": {}, "mine": []}
    return d


def reply(r, reactions: dict | None = None) -> dict[str, Any]:
    gone = r.visibility != VISIBLE
    return {
        "id": str(r.id),
        "author": None if gone else author(r.author),
        "quote_reply_id": str(r.quote_reply_id) if r.quote_reply_id else None,
        "body_html": "" if gone else r.body_html,
        "body_md": "" if gone else r.body_md,
        "created_at": r.created_at.isoformat(),
        "edited_at": r.edited_at.isoformat() if r.edited_at else None,
        "visibility": r.visibility,
        "reactions": reactions or {"counts": {}, "mine": []},
    }


def wall(w, reactions: dict | None = None, reply_count: int = 0) -> dict[str, Any]:
    return {
        "id": str(w.id),
        "number": w.number,
        "author": author(w.author),
        "body": w.body,
        "parent_id": str(w.parent_id) if w.parent_id else None,
        "created_at": w.created_at.isoformat(),
        "edited_at": w.edited_at.isoformat() if w.edited_at else None,
        "reactions": reactions or {"counts": {}, "mine": []},
        "reply_count": reply_count,
    }


def paginate(db: Session, q: Any, page_no: int, per_page: int, *order: Any) -> tuple[list, int]:
    """One page of q's rows in the given order, and how many rows q has in all."""
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(*order).offset((page_no - 1) * per_page).limit(per_page)).unique().all()
    return list(rows), total


def page(items: list, page_no: int, per_page: int, total: int) -> dict[str, Any]:
    return {
        "items": items,
        "page": page_no,
        "per_page": per_page,
        "total": total,
        "pages": max(1, -(-total // per_page)),
    }
