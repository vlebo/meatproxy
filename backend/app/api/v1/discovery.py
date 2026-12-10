"""Meat directory and profiles, archive, webring, signals, reports, appeals, stats."""

import random
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import exists, func, select, update
from sqlalchemy.orm import Session as DB
from sqlalchemy.orm import aliased

from app.api.route import DBRoute
from app.api.v1.auth import client_ip, deep_page_limit, scan_limit
from app.api.v1.community import slugify
from app.api.v1.me import clean_url
from app.auth.deps import current_user, optional_user
from app.core import ratelimit
from app.core.catalog import (
    ARCHIVE_CATEGORIES,
    BADGES,
    CHECKIN_STATUSES,
    HUMAN_CLASSES,
    REACTIONS,
    REPORT_CATEGORIES,
    WEBRING_CATEGORIES,
)
from app.core.db import INT_MAX, get_db, xact_lock
from app.models import (
    Appeal,
    ArchiveEntry,
    Channel,
    GuestbookEntry,
    Notification,
    Profile,
    Quote,
    Report,
    Thread,
    User,
    WallPost,
    WebringSite,
)
from app.models._base import VISIBLE
from app.moderation.targets import resolve
from app.schemas import public
from app.services import settings as site_settings
from app.services.community import require_can_post

router = APIRouter(route_class=DBRoute)


def listed_users():
    return (
        select(User)
        .join(Profile)
        .where(User.status == "active", User.email_verified_at.is_not(None), Profile.in_directory)
    )


# ---------------------------------------------------------------- Meat
@router.get("/meat", tags=["meat"], dependencies=[Depends(deep_page_limit)])
def directory(
    request: Request,
    q: str | None = Query(None, max_length=48),
    human_class: str | None = None,
    interest: str | None = Query(None, max_length=32),
    page: int = Query(1, ge=1, le=500),
    per_page: int = Query(24, ge=1, le=48),
    db: DB = Depends(get_db),
) -> dict:
    if interest:  # scans every listed profile's JSON: same per-IP budget as search
        ratelimit.check(db, f"search:{client_ip(request)}", 30, 60)
    stmt = listed_users()
    if q:
        stmt = stmt.where(User.username_lower.contains(q.lower(), autoescape=True))  # _ and % are literal
    if human_class:
        stmt = stmt.where(Profile.human_class == human_class)
    if interest:
        tag = func.json_array_elements_text(Profile.interests).table_valued("value").alias("tag")
        stmt = stmt.where(exists(select(1).select_from(tag).where(func.lower(tag.c.value) == interest.lower())))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(db.scalars(stmt.order_by(User.created_at.desc()).offset((page - 1) * per_page).limit(per_page)))
    return {**public.page([public.card(u) for u in rows], page, per_page, total), "classes": HUMAN_CLASSES}


@router.get("/meat/random", tags=["meat"], dependencies=[Depends(scan_limit)])
def random_human(db: DB = Depends(get_db)) -> dict:
    u = db.scalar(listed_users().order_by(func.random()).limit(1))
    if u is None:
        raise HTTPException(404, "No humans detected. They may have gone outside.")
    return public.card(u)


@router.get("/meat/{username}", tags=["meat"])
def profile(username: str, viewer: User | None = Depends(optional_user), db: DB = Depends(get_db)) -> dict:
    return public.profile(db, visible_user(db, username, viewer), viewer)


def visible_user(db: DB, username: str, viewer: User | None) -> User:
    """An active account, as its profile and guestbook show it. Unverified accounts are visible only to themselves:
    otherwise a bot that never verifies gets a public page."""
    u = db.scalar(select(User).where(User.username_lower == username.lower(), User.status == "active"))
    if u is None or (not u.is_verified and not (viewer and viewer.id == u.id)):
        raise HTTPException(404, "Human not found.")
    return u


# ---------------------------------------------------------------- Archive & webring
class ArchiveIn(BaseModel):
    title: str = Field(min_length=3, max_length=140, pattern=r"\S")
    description: str = Field(min_length=10, max_length=500, pattern=r"\S")
    commentary: str | None = Field(None, max_length=4000)
    url: str | None = None
    category: str
    credit_submitter: bool = False

    @field_validator("url")
    @classmethod
    def _u(cls, v: str | None) -> str | None:
        return clean_url(v)


def archive_out(e: ArchiveEntry) -> dict:
    return {
        "id": str(e.id),
        "number": e.number,
        "title": e.title,
        "description": e.description,
        "commentary": e.commentary,
        "url": e.url,
        "category": e.category,
        "created_at": e.created_at.isoformat(),
        "contributor": public.author(e.submitter) if e.credit_submitter and e.submitter else None,
    }


@router.get("/archive", tags=["archive"], dependencies=[Depends(deep_page_limit)])
def archive(
    category: str | None = None,
    page: int = Query(1, ge=1, le=500),
    per_page: int = Query(20, ge=1, le=50),
    db: DB = Depends(get_db),
) -> dict:
    q = select(ArchiveEntry).where(ArchiveEntry.status == "approved")
    if category:
        q = q.where(ArchiveEntry.category == category)
    rows, total = public.paginate(db, q, page, per_page, ArchiveEntry.created_at.desc())
    return {**public.page([archive_out(e) for e in rows], page, per_page, total), "categories": ARCHIVE_CATEGORIES}


@router.get("/archive/random", tags=["archive"], dependencies=[Depends(scan_limit)])
def archive_random(db: DB = Depends(get_db)) -> dict:
    e = db.scalar(select(ArchiveEntry).where(ArchiveEntry.status == "approved").order_by(func.random()).limit(1))
    if e is None:
        raise HTTPException(404, "The archive is empty. Humanity has yet to submit evidence.")
    return archive_out(e)


@router.get("/archive/{number}", tags=["archive"])
def archive_entry(number: int = Path(ge=1, le=INT_MAX), db: DB = Depends(get_db)) -> dict:
    e = db.scalar(select(ArchiveEntry).where(ArchiveEntry.number == number, ArchiveEntry.status == "approved"))
    if e is None:
        raise HTTPException(404, "Artifact not found.")
    return archive_out(e)


@router.post("/archive/submissions", status_code=201, tags=["archive"])
def submit_archive(body: ArchiveIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    # The URL field stays out of the link rule: submitting one is the point, and a moderator reviews it first.
    text = " ".join(filter(None, (body.title, body.description, body.commentary)))
    require_can_post(db, user, text, "archive", None, urls=body.url or "")
    if body.category not in ARCHIVE_CATEGORIES:
        raise HTTPException(422, "Unknown category.")
    ratelimit.check(db, f"archive:{user.id}", 5, 86400)
    db.add(ArchiveEntry(**body.model_dump(), submitter_id=user.id))
    db.commit()
    return {"message": "Submission received. A Network Operator will review it."}


class WebringIn(BaseModel):
    name: str = Field(min_length=2, max_length=80, pattern=r"\S")
    description: str = Field(min_length=10, max_length=280, pattern=r"\S")
    url: str
    category: str
    show_owner: bool = True

    @field_validator("url")
    @classmethod
    def _u(cls, v: str) -> str:
        out = clean_url(v)
        if not out:
            raise ValueError("URL required.")
        return out


def site_out(s: WebringSite) -> dict:
    return {
        "id": str(s.id),  # report target
        "slug": s.slug,
        "name": s.name,
        "description": s.description,
        "url": s.url,
        "category": s.category,
        "owner": public.author(s.owner) if s.show_owner and s.owner else None,
    }


def approved_sites(db: DB) -> list[WebringSite]:
    return list(db.scalars(select(WebringSite).where(WebringSite.status == "approved").order_by(WebringSite.number)))


@router.get("/webring", tags=["webring"])
def webring(db: DB = Depends(get_db)) -> dict:
    return {
        "enabled": bool(site_settings.get(db, "webring_enabled")),
        "sites": [site_out(s) for s in approved_sites(db)],
        "categories": WEBRING_CATEGORIES,
    }


@router.get("/webring/random", tags=["webring"], dependencies=[Depends(scan_limit)])
def webring_random(db: DB = Depends(get_db)) -> dict:
    sites = approved_sites(db)
    if not sites:
        raise HTTPException(404, "The webring is waiting for its first website.")
    return site_out(random.choice(sites))  # noqa: S311 - not security sensitive


@router.get("/webring/go", tags=["webring"], include_in_schema=False, dependencies=[Depends(scan_limit)])
def webring_go(
    direction: str = Query(pattern="^(next|previous|random)$"), site: str | None = None, db: DB = Depends(get_db)
) -> RedirectResponse:
    """Redirects only to stored, approved URLs. Never to a caller-supplied URL (no open redirect)."""
    sites = approved_sites(db)
    if not sites:
        return RedirectResponse("/webring", 302)
    if direction == "random":
        target = random.choice(sites)  # noqa: S311
    else:
        idx = next((i for i, s in enumerate(sites) if s.slug == site), -1)
        step = 1 if direction == "next" else -1
        target = sites[(idx + step) % len(sites)] if idx >= 0 else sites[0]
    return RedirectResponse(target.url, 302)


@router.post("/webring/submissions", status_code=201, tags=["webring"])
def submit_site(body: WebringIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    if not site_settings.get(db, "webring_enabled"):
        raise HTTPException(403, "Webring submissions are paused.")
    require_can_post(db, user, f"{body.name} {body.description}", "webring", None, urls=body.url)  # URL: blocklist only
    if body.category not in WEBRING_CATEGORIES:
        raise HTTPException(422, "Unknown category.")
    ratelimit.check(db, f"webring:{user.id}", 3, 86400)
    base = slugify(body.name, "site", 30)
    xact_lock(db, f"webring-slug:{base}")  # two sites with the same name at once: the second waits, then sees it taken
    slug = base
    while db.scalar(select(WebringSite.id).where(WebringSite.slug == slug)):
        slug = f"{base}-{uuid.uuid4().hex[:4]}"
    db.add(WebringSite(**body.model_dump(), slug=slug, owner_id=user.id))
    db.commit()
    return {"message": "Submission received. A Network Operator will review it.", "slug": slug}


# ---------------------------------------------------------------- MeatQuotes
class QuoteIn(BaseModel):
    body: str = Field(min_length=10, max_length=2000, pattern=r"\S")
    context: str | None = Field(None, max_length=140)
    credit_submitter: bool = False


def quote_out(q: Quote, reactions: dict | None = None) -> dict:
    return {
        "id": str(q.id),
        "number": q.number,
        "body": q.body,
        "context": q.context,
        "created_at": q.created_at.isoformat(),
        "contributor": public.author(q.submitter) if q.credit_submitter and q.submitter else None,
        "reactions": reactions or {"counts": {}, "mine": []},
    }


def approved_quotes():
    return select(Quote).where(Quote.status == "approved")


@router.get("/quotes", tags=["quotes"], dependencies=[Depends(deep_page_limit)])
def quotes(
    page: int = Query(1, ge=1, le=500),
    per_page: int = Query(20, ge=1, le=50),
    viewer: User | None = Depends(optional_user),
    db: DB = Depends(get_db),
) -> dict:
    total = db.scalar(select(func.count()).select_from(approved_quotes().subquery())) or 0
    rows = db.scalars(
        approved_quotes().order_by(Quote.number.desc()).offset((page - 1) * per_page).limit(per_page)
    ).all()
    rx = public.reactions_for(db, "quote", [q.id for q in rows], viewer)
    return public.page([quote_out(q, rx.get(q.id)) for q in rows], page, per_page, total)


@router.get("/quotes/random", tags=["quotes"], dependencies=[Depends(scan_limit)])
def quote_random(db: DB = Depends(get_db)) -> dict:
    q = db.scalar(approved_quotes().order_by(func.random()).limit(1))
    if q is None:
        raise HTTPException(404, "No quotes yet. Humanity is being unusually sensible.")
    return quote_out(q)


@router.get("/quotes/{number}", tags=["quotes"])
def quote(
    number: int = Path(ge=1, le=INT_MAX), viewer: User | None = Depends(optional_user), db: DB = Depends(get_db)
) -> dict:
    q = db.scalar(approved_quotes().where(Quote.number == number))
    if q is None:
        raise HTTPException(404, "Quote not found. It may have been lost to a log rotation.")
    return quote_out(q, public.reactions_for(db, "quote", [q.id], viewer).get(q.id))


@router.post("/quotes/submissions", status_code=201, tags=["quotes"])
def submit_quote(body: QuoteIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    # Same gate as every public write (verified, restrictions, links, blocked patterns, hourly limit).
    require_can_post(db, user, body.body + " " + (body.context or ""), "quote", "wall_posts_per_hour")
    db.add(Quote(**body.model_dump(), submitter_id=user.id))
    db.commit()
    return {"message": "Quote received. A Meatkeeper will check it for private details before it goes live."}


# ---------------------------------------------------------------- Signals
@router.get("/signals", tags=["signals"])
def signals(
    page: int = Query(1, ge=1, le=1000),
    per_page: int = Query(30, ge=1, le=50),
    user: User = Depends(current_user),
    db: DB = Depends(get_db),
) -> dict:
    q = select(Notification).where(Notification.user_id == user.id)
    unread = db.scalar(select(func.count()).where(Notification.user_id == user.id, Notification.read_at.is_(None))) or 0
    rows, total = public.paginate(db, q, page, per_page, Notification.created_at.desc())
    items = [
        {
            "id": str(n.id),
            "kind": n.kind,
            "text": n.text,
            "link": n.link,
            "created_at": n.created_at.isoformat(),
            "read": n.read_at is not None,
        }
        for n in rows
    ]
    return {**public.page(items, page, per_page, total), "unread": unread}


class SignalPatch(BaseModel):
    read: bool


@router.patch("/signals/{signal_id}", tags=["signals"])
def mark_signal(
    signal_id: uuid.UUID, body: SignalPatch, user: User = Depends(current_user), db: DB = Depends(get_db)
) -> dict:
    n = db.get(Notification, signal_id)
    if n is None or n.user_id != user.id:
        raise HTTPException(404, "Signal not found.")
    n.read_at = datetime.now(UTC) if body.read else None
    db.commit()
    return {"read": body.read}


@router.post("/signals/read-all", tags=["signals"])
def read_all(user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    db.commit()
    return {"message": "No notifications. You are free."}


# ---------------------------------------------------------------- Reports, appeals
class ReportIn(BaseModel):
    target_type: str
    target_id: str = Field(max_length=64)  # UUID, or a username for target_type=profile
    category: str
    note: str | None = Field(None, max_length=1000)


@router.post("/reports", status_code=201, tags=["moderation"])
def report(body: ReportIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    if not user.is_verified:  # an unverified throwaway must not be able to fill the moderators' queue
        raise HTTPException(403, "Verify your email first.")
    if body.category not in REPORT_CATEGORIES:
        raise HTTPException(422, "Unknown report category.")
    if body.target_type == "profile" and not _is_uuid(body.target_id):
        u = db.scalar(select(User).where(User.username_lower == body.target_id.lower(), User.status != "deleted"))
        target_id = u.id if u else None
    else:
        target_id = uuid.UUID(body.target_id) if _is_uuid(body.target_id) else None
    if target_id is None or resolve(db, body.target_type, target_id) is None:
        raise HTTPException(404, "Reported content not found.")
    ratelimit.check(db, f"report:{user.id}", 20, 3600)
    xact_lock(db, f"report:{user.id}:{target_id}")
    dup = db.scalar(
        select(Report.id).where(Report.reporter_id == user.id, Report.target_id == target_id, Report.status == "open")
    )
    if not dup:
        db.add(
            Report(
                reporter_id=user.id,
                target_type=body.target_type,
                target_id=target_id,
                category=body.category,
                note=body.note,
            )
        )
        db.commit()
    return {"message": "Thank you. A Meatkeeper will take a look."}


def _is_uuid(v: str) -> bool:
    try:
        uuid.UUID(v)
        return True
    except ValueError:
        return False


class AppealIn(BaseModel):
    body: str = Field(min_length=10, max_length=2000, pattern=r"\S")


@router.post("/appeals", status_code=201, tags=["moderation"])
def appeal(body: AppealIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    if not user.is_verified:
        raise HTTPException(403, "Verify your email first.")
    if db.scalar(select(Appeal.id).where(Appeal.user_id == user.id, Appeal.status == "open")):
        raise HTTPException(409, "You already have an open appeal.")  # before the limit: retries don't use it up
    ratelimit.check(db, f"appeal:{user.id}", 3, 86400)
    xact_lock(db, f"appeal:{user.id}")  # one open appeal per human, also under parallel requests (re-checked below)
    if db.scalar(select(Appeal.id).where(Appeal.user_id == user.id, Appeal.status == "open")):
        raise HTTPException(409, "You already have an open appeal.")
    db.add(Appeal(user_id=user.id, body=body.body))
    db.commit()
    return {"message": "Appeal recorded. An administrator will review it."}


@router.get("/me/appeals", tags=["moderation"])
def my_appeals(user: User = Depends(current_user), db: DB = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(Appeal).where(Appeal.user_id == user.id).order_by(Appeal.created_at.desc()))
    return [
        {
            "id": str(a.id),
            "body": a.body,
            "status": a.status,
            "decision": a.decision,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


# ---------------------------------------------------------------- Network
@router.get("/network/statistics", tags=["network"])
def network_stats(db: DB = Depends(get_db)) -> dict:
    """Only real counts. Presence counts only humans who opted in."""
    since = datetime.now(UTC) - timedelta(minutes=15)
    parent = aliased(WallPost)
    return {
        "registered_humans": db.scalar(
            select(func.count()).where(User.status == "active", User.email_verified_at.is_not(None))
        )
        or 0,
        # The same rules as the wall and forum lists: no replies under removed posts, no threads in closed channels.
        "public_transmissions": db.scalar(
            select(func.count()).where(
                WallPost.visibility == VISIBLE,
                ~exists().where(parent.id == WallPost.parent_id, parent.visibility != VISIBLE),
            )
        )
        or 0,
        "threads": db.scalar(
            select(func.count()).select_from(Thread).join(Channel).where(Thread.visibility == VISIBLE, Channel.enabled)
        )
        or 0,
        "guestbook_entries": db.scalar(
            select(func.count()).where(GuestbookEntry.status == "approved", GuestbookEntry.profile_user_id.is_(None))
        )
        or 0,
        "operational_humans": db.scalar(
            select(func.count())
            .select_from(User)
            .join(Profile)
            .where(User.last_active_at >= since, Profile.show_presence, User.status == "active")
        )
        or 0,
    }


@router.get("/network/new-nodes", tags=["network"])
def new_nodes(limit: int = Query(8, ge=1, le=24), db: DB = Depends(get_db)) -> list[dict]:
    return [public.card(u) for u in db.scalars(listed_users().order_by(User.created_at.desc()).limit(limit))]


@router.get("/catalog", tags=["network"])
def catalog(db: DB = Depends(get_db)) -> dict:
    disabled = set(site_settings.get(db, "disabled_reactions"))
    return {
        "reactions": {k: v for k, v in REACTIONS.items() if k not in disabled},
        "badges": {k: {"name": v[0], "description": v[1], "kind": v[2]} for k, v in BADGES.items()},
        "human_classes": HUMAN_CLASSES,
        "checkin_statuses": CHECKIN_STATUSES,
        "report_categories": REPORT_CATEGORIES,
        "archive_categories": ARCHIVE_CATEGORIES,
        "webring_categories": WEBRING_CATEGORIES,
    }


@router.get("/site", tags=["network"])
def public_site_config(db: DB = Depends(get_db)) -> dict:
    cfg = site_settings.get_all(db)
    keys = (
        "registration_enabled",
        "maintenance_mode",
        "anonymous_guestbook_enabled",
        "featured_lab_tool",
        "webring_enabled",
    )
    return {k: cfg[k] for k in keys}
