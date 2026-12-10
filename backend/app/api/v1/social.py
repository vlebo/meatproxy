"""Wall, reactions, guestbooks, daily, manifesto."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Literal, cast

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session as DB

from app.api.route import DBRoute
from app.api.v1.auth import client_ip, deep_page_limit, scan_limit
from app.api.v1.discovery import visible_user
from app.api.v1.me import clean_url
from app.auth.deps import current_user, optional_user
from app.core import ratelimit
from app.core.catalog import CHECKIN_STATUSES, REACTIONS
from app.core.db import INT_MAX, get_db, xact_lock
from app.core.markdown import count_links
from app.core.security import ip_hash
from app.models import (
    DailyCheckin,
    DailyQuestion,
    DailyResponse,
    GuestbookEntry,
    ManifestoSignature,
    Quote,
    Reaction,
    Reply,
    Thread,
    User,
    WallPost,
)
from app.models._base import VISIBLE
from app.schemas import public
from app.services import settings as site_settings
from app.services.community import award, check_content, erase, pick_random, require_can_post, signal

router = APIRouter(route_class=DBRoute)


# ---------------------------------------------------------------- Wall
class WallIn(BaseModel):
    body: str = Field(min_length=1, max_length=500, pattern=r"\S")


def wall_or_404(db: DB, ref: str, author: User | None = None) -> WallPost:
    """A visible post. With author: that author's own visible post, even under a removed parent (they may delete it)."""
    q = select(WallPost)
    try:
        q = (
            q.where(WallPost.number == int(ref))
            if ref.isascii() and ref.isdigit() and int(ref) <= INT_MAX
            else q.where(WallPost.id == uuid.UUID(ref))
        )
    except ValueError:
        raise HTTPException(404, "Transmission lost in the void.") from None
    w = db.scalar(q)
    if author is not None:
        if w is None or w.author_id != author.id or w.visibility != VISIBLE:
            raise HTTPException(404, "Transmission lost in the void.")
    elif w is None or not wall_visible(db, w):
        raise HTTPException(404, "Transmission lost in the void.")
    return w


def wall_visible(db: DB, w: WallPost) -> bool:
    """A reply is only as visible as the transmission it answers."""
    parent = db.get(WallPost, w.parent_id) if w.parent_id else None
    return w.visibility == VISIBLE and (parent is None or parent.visibility == VISIBLE)


@router.get("/wall", tags=["wall"], dependencies=[Depends(deep_page_limit)])
def wall(
    page: int = Query(1, ge=1, le=1_000_000),  # far past any real page, yet the database offset can't overflow
    per_page: int = Query(25, ge=1, le=50),
    author: str | None = None,
    viewer: User | None = Depends(optional_user),
    db: DB = Depends(get_db),
) -> dict:
    q = select(WallPost).where(WallPost.parent_id.is_(None), WallPost.visibility == VISIBLE)
    if author:
        u = db.scalar(select(User).where(User.username_lower == author.lower()))
        if u is None or u.profile is None or not u.profile.show_activity:
            return public.page([], page, per_page, 0)
        q = q.where(WallPost.author_id == u.id)
    rows, total = public.paginate(db, q, page, per_page, WallPost.created_at.desc())
    ids = [w.id for w in rows]
    rx = public.reactions_for(db, "wall", ids, viewer)
    counts = (
        dict(
            db.execute(
                select(WallPost.parent_id, func.count())
                .where(WallPost.parent_id.in_(ids), WallPost.visibility == VISIBLE)
                .group_by(WallPost.parent_id)
            ).all()
        )
        if ids
        else {}
    )
    items = [public.wall(w, rx.get(w.id), counts.get(w.id, 0)) for w in rows]
    for item, w in zip(items, rows, strict=True):
        item["can_edit"] = bool(viewer and viewer.id == w.author_id)
    return public.page(items, page, per_page, total)


@router.post("/wall", status_code=201, tags=["wall"])
def post_wall(body: WallIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    require_can_post(db, user, body.body, "wall", "wall_posts_per_hour")
    w = WallPost(author_id=user.id, body=body.body.strip())
    db.add(w)
    award(db, user, "first-transmission")
    db.commit()
    return public.wall(w)


@router.get("/wall/random", tags=["wall"], dependencies=[Depends(scan_limit)])
def random_wall(db: DB = Depends(get_db)) -> dict:
    """For "Take me somewhere weird": any public top-level transmission, at random."""
    w = pick_random(
        db, select(WallPost).where(WallPost.parent_id.is_(None), WallPost.visibility == VISIBLE), WallPost.number
    )
    if w is None:
        raise HTTPException(404, "No transmissions detected. Humanity appears to be outside.")
    return {"number": w.number}


@router.get("/wall/{ref}", tags=["wall"])
def get_wall(ref: str, viewer: User | None = Depends(optional_user), db: DB = Depends(get_db)) -> dict:
    w = wall_or_404(db, ref)
    replies = db.scalars(
        select(WallPost)
        .where(WallPost.parent_id == w.id, WallPost.visibility == VISIBLE)
        .order_by(WallPost.created_at)
        .limit(200)  # shortcut: no paging; the page says when replies are cut off. Page them if posts get this busy.
    ).all()
    rx = public.reactions_for(db, "wall", [w.id, *[r.id for r in replies]], viewer)
    total = db.scalar(select(func.count()).where(WallPost.parent_id == w.id, WallPost.visibility == VISIBLE)) or 0
    out = public.wall(w, rx.get(w.id), total)
    out["can_edit"] = bool(viewer and viewer.id == w.author_id)
    out["replies"] = [
        {**public.wall(r, rx.get(r.id)), "can_edit": bool(viewer and viewer.id == r.author_id)} for r in replies
    ]
    return out


@router.patch("/wall/{ref}", tags=["wall"])
def edit_wall(ref: str, body: WallIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    w = wall_or_404(db, ref)
    if w.author_id != user.id:
        raise HTTPException(404, "Transmission lost in the void.")
    require_can_post(db, user, body.body, "edit", "replies_per_hour")
    w.body, w.edited_at = body.body.strip(), datetime.now(UTC)
    db.commit()
    return public.wall(w)


@router.delete("/wall/{ref}", tags=["wall"])
def delete_wall(ref: str, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    w = wall_or_404(db, ref, author=user)
    erase(w)
    db.commit()
    return {"message": "Transmission deleted."}


@router.post("/wall/{ref}/replies", status_code=201, tags=["wall"])
def reply_wall(ref: str, body: WallIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    parent = wall_or_404(db, ref)
    if parent.parent_id:
        raise HTTPException(422, "Replies nest one level deep. Humans get lost otherwise.")
    require_can_post(db, user, body.body, "wall", "wall_posts_per_hour")
    r = WallPost(author_id=user.id, body=body.body.strip(), parent_id=parent.id)
    db.add(r)
    signal(
        db,
        parent.author_id,
        "wall_reply",
        f"{user.username} replied to your transmission #{parent.number}",
        f"/wall/{parent.number}",
        actor=user,
    )
    db.commit()
    return public.wall(r)


# ---------------------------------------------------------------- Reactions
class ReactionIn(BaseModel):
    target_type: Literal["thread", "reply", "wall", "quote"]
    target_id: uuid.UUID
    kind: str


MODELS: dict[str, type[Thread | Reply | WallPost | Quote]] = {
    "thread": Thread,
    "reply": Reply,
    "wall": WallPost,
    "quote": Quote,
}
MAX_REACTIONS_PER_ITEM = 3


@router.post("/reactions", status_code=201, tags=["reactions"])
def react(body: ReactionIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    if body.kind not in REACTIONS or body.kind in site_settings.get(db, "disabled_reactions"):
        raise HTTPException(422, "Unknown reaction.")
    require_can_post(db, user, "", "react", None)  # verified, not restricted; own limit below
    target = cast(Thread | Reply | WallPost | Quote | None, db.get(MODELS[body.target_type], body.target_id))
    # Quotes are reviewed submissions (status); everything else uses visibility.
    if target is None or (target.status != "approved" if isinstance(target, Quote) else target.visibility != VISIBLE):
        raise HTTPException(404, "Not found.")
    if isinstance(target, WallPost) and not wall_visible(db, target):
        raise HTTPException(404, "Not found.")
    # Thread content also needs a visible thread in an enabled channel (a reply's own visibility isn't enough).
    thread = target.thread if isinstance(target, Reply) else target if isinstance(target, Thread) else None
    if thread is not None and (thread.visibility != VISIBLE or not thread.channel.enabled):
        raise HTTPException(404, "Not found.")
    ratelimit.check(db, f"react:{user.id}", 120, 3600)
    # Serialize this user's reactions on this item until commit, so parallel requests can't all pass the cap check.
    xact_lock(db, f"react:{user.id}:{body.target_id}")
    mine = db.scalars(
        select(Reaction).where(
            Reaction.user_id == user.id, Reaction.target_type == body.target_type, Reaction.target_id == body.target_id
        )
    ).all()
    existing = next((r for r in mine if r.kind == body.kind), None)
    if existing:  # already there (say, from another tab): the client must not count it again
        return {"id": str(existing.id), "changed": False}
    if len(mine) >= MAX_REACTIONS_PER_ITEM:
        raise HTTPException(422, f"Max {MAX_REACTIONS_PER_ITEM} reactions per item. Humans have limits.")
    r = Reaction(user_id=user.id, target_type=body.target_type, target_id=body.target_id, kind=body.kind)
    db.add(r)
    db.commit()
    return {"id": str(r.id), "changed": True}


@router.delete("/reactions", tags=["reactions"])
def unreact(body: ReactionIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    r = db.scalar(
        select(Reaction).where(
            Reaction.user_id == user.id,
            Reaction.target_type == body.target_type,
            Reaction.target_id == body.target_id,
            Reaction.kind == body.kind,
        )
    )
    if r:
        db.delete(r)
        db.commit()
    return {"message": "Reaction removed.", "changed": r is not None}


# ---------------------------------------------------------------- Guestbook
class ProfileGuestbookIn(BaseModel):  # a member signs with their username: no name or location to give
    message: str = Field(min_length=2, max_length=1000, pattern=r"\S")
    website: str | None = Field(None, max_length=255)
    # Anti-spam: honeypot must stay empty; form_ts is when the form was rendered (ms epoch).
    homepage_url: str | None = Field(None, max_length=255)
    form_ts: int | None = None

    @field_validator("website")
    @classmethod
    def _w(cls, v: str | None) -> str | None:
        return clean_url(v)


class GuestbookIn(ProfileGuestbookIn):
    name: str = Field(min_length=1, max_length=48, pattern=r"\S")
    location: str | None = Field(None, max_length=48)


def gb_out(e: GuestbookEntry) -> dict:
    return {
        "id": str(e.id),
        "number": e.number,
        "name": e.name,
        "location": e.location,
        "message": e.message,
        "website": e.website,
        "created_at": e.created_at.isoformat(),
        "author": public.author(e.author) if e.author_id else None,
    }


def anti_spam(body: ProfileGuestbookIn) -> None:
    if body.homepage_url:
        raise HTTPException(422, "Submission rejected.")
    now_ms = int(datetime.now(UTC).timestamp() * 1000)
    if body.form_ts is None or now_ms - body.form_ts < 3000 or now_ms - body.form_ts > 86_400_000:
        raise HTTPException(422, "That was suspiciously fast for a human. Please try again.")
    if count_links(body.message) > 1:
        raise HTTPException(422, "Guestbook entries may contain at most one link.")


@router.get("/guestbook", tags=["guestbook"], dependencies=[Depends(deep_page_limit)])
def guestbook(
    page: int = Query(1, ge=1, le=1_000_000), per_page: int = Query(20, ge=1, le=50), db: DB = Depends(get_db)
) -> dict:
    q = select(GuestbookEntry).where(GuestbookEntry.profile_user_id.is_(None), GuestbookEntry.status == "approved")
    rows, total = public.paginate(db, q, page, per_page, GuestbookEntry.created_at.desc())
    return {
        **public.page([gb_out(e) for e in rows], page, per_page, total),
        "anonymous_enabled": bool(site_settings.get(db, "anonymous_guestbook_enabled")),
        "members_premoderated": bool(site_settings.get(db, "members_guestbook_premoderated")),
    }


def refuse_duplicate(db: DB, message: str, profile_id: uuid.UUID | None, author: User | None, iph: str | None) -> None:
    """The same message from the same person (or, signed out, the same network) to the same guestbook within a day.

    Call after the last commit before the insert: the lock holds until then, so two identical posts can't both pass.
    """
    sender = f"u:{author.id}" if author else f"ip:{iph}"
    xact_lock(db, f"guestbook:{profile_id}:{sender}")
    who = GuestbookEntry.author_id == author.id if author else GuestbookEntry.ip_hash == iph
    if db.scalar(
        select(GuestbookEntry.id)
        .where(
            GuestbookEntry.message == message.strip(),  # stored stripped: padding must not bypass this
            GuestbookEntry.profile_user_id.is_not_distinct_from(profile_id),
            GuestbookEntry.created_at > datetime.now(UTC) - timedelta(days=1),
            who,
        )
        .limit(1)
    ):
        raise HTTPException(409, "This exact evidence of existence was already submitted.")


@router.post("/guestbook", status_code=201, tags=["guestbook"])
def sign_guestbook(
    body: GuestbookIn, request: Request, viewer: User | None = Depends(optional_user), db: DB = Depends(get_db)
) -> dict:
    anti_spam(body)
    cfg = site_settings.get_all(db)
    iph = ip_hash(client_ip(request))
    if viewer is None:  # members have their own per-account limit (require_can_post); a shared office IP is fine
        if not cfg["anonymous_guestbook_enabled"]:
            raise HTTPException(403, "Anonymous guestbook signing is paused. Join the network to sign.")
        ratelimit.check(db, f"gb-ip:{iph}", 5, 3600)
    text = " ".join(filter(None, (body.name, body.location, body.website, body.message)))
    if viewer:
        require_can_post(db, viewer, text, "guestbook", "wall_posts_per_hour")
    else:  # same maintenance, link-count and blocklist rules
        check_content(db, None, text)
    refuse_duplicate(db, body.message, None, viewer, iph)
    immediate = viewer is not None and not cfg["members_guestbook_premoderated"]
    e = GuestbookEntry(
        name=viewer.username if viewer else body.name.strip(),  # a member signs as themselves
        message=body.message.strip(),
        location=body.location,
        website=body.website,
        author_id=viewer.id if viewer else None,
        status="approved" if immediate else "pending",
        ip_hash=iph,
    )
    db.add(e)
    if viewer and immediate:  # a held entry earns it when a moderator approves it (admin.py)
        award(db, viewer, "evidence-of-existence")
    db.commit()
    return {
        **gb_out(e),
        "status": e.status,
        "message_text": "Evidence recorded." if immediate else "Evidence received. A Meatkeeper will review it.",
    }


@router.get("/meat/{username}/guestbook", tags=["guestbook"], dependencies=[Depends(deep_page_limit)])
def profile_guestbook(
    username: str,
    page: int = Query(1, ge=1, le=1_000_000),
    per_page: int = Query(20, ge=1, le=50),
    viewer: User | None = Depends(optional_user),
    db: DB = Depends(get_db),
) -> dict:
    owner = visible_user(db, username, viewer)
    q = select(GuestbookEntry).where(GuestbookEntry.profile_user_id == owner.id)
    is_owner = viewer is not None and viewer.id == owner.id
    if owner.profile.guestbook_mode == "off" and not is_owner:  # switched off: the entries are not public
        return {**public.page([], page, per_page, 0), "mode": "off"}
    q = q.where(GuestbookEntry.status.in_(["approved", "hidden"] if is_owner else ["approved"]))
    rows, total = public.paginate(db, q, page, per_page, GuestbookEntry.created_at.desc())
    items = [{**gb_out(e), "status": e.status} if is_owner else gb_out(e) for e in rows]
    return {**public.page(items, page, per_page, total), "mode": owner.profile.guestbook_mode}


@router.post("/meat/{username}/guestbook", status_code=201, tags=["guestbook"])
def sign_profile_guestbook(
    username: str, body: ProfileGuestbookIn, user: User = Depends(current_user), db: DB = Depends(get_db)
) -> dict:
    owner = visible_user(db, username, user)
    if owner.profile.guestbook_mode == "off":
        raise HTTPException(403, "This human's guestbook is closed.")
    anti_spam(body)
    require_can_post(db, user, f"{body.website or ''} {body.message}", "guestbook", "wall_posts_per_hour")
    refuse_duplicate(db, body.message, owner.id, user, None)
    e = GuestbookEntry(
        profile_user_id=owner.id,
        author_id=user.id,
        name=user.username,
        message=body.message.strip(),
        website=body.website,
        status="approved",
    )
    db.add(e)
    signal(
        db,
        owner.id,
        "guestbook",
        f"{user.username} signed your guestbook",
        f"/meat/{owner.username}#guestbook",
        actor=user,
    )
    db.commit()
    return gb_out(e)


class GbOwnerAction(BaseModel):
    hidden: bool


@router.patch("/me/guestbook/{entry_id}", tags=["guestbook"])
def owner_hide(
    entry_id: uuid.UUID, body: GbOwnerAction, user: User = Depends(current_user), db: DB = Depends(get_db)
) -> dict:
    e = db.get(GuestbookEntry, entry_id)
    if e is None or e.profile_user_id != user.id or e.status not in ("approved", "hidden"):
        raise HTTPException(404, "Not found.")
    e.status = "hidden" if body.hidden else "approved"
    db.commit()
    return {"status": e.status}


# ---------------------------------------------------------------- Daily
def today() -> date:
    return datetime.now(UTC).date()


def questions_for(db: DB, days: list[date]) -> dict[date, DailyQuestion | None]:
    """A day that has answers keeps the question they answered, so adding questions never rewrites history."""
    questions = db.scalars(select(DailyQuestion).order_by(DailyQuestion.id)).all()
    by_id = {q.id: q for q in questions}
    pinned = {q.scheduled_for: q for q in questions if q.scheduled_for}
    pool = [q for q in questions if q.active and q.scheduled_for is None]
    answered = dict(
        db.execute(
            select(DailyResponse.day, func.min(DailyResponse.question_id))
            .where(DailyResponse.day.in_(days))
            .group_by(DailyResponse.day)
        ).all()
    )
    out: dict[date, DailyQuestion | None] = {}
    for day in days:
        if day in answered:
            out[day] = by_id.get(answered[day])
        elif day in pinned:
            out[day] = pinned[day]
        else:
            out[day] = pool[day.toordinal() % len(pool)] if pool else None  # deterministic rotation
    return out


def question_for(db: DB, day: date) -> DailyQuestion | None:
    return questions_for(db, [day])[day]


def checkin_stats(db: DB, day: date) -> dict:
    rows = dict(
        db.execute(
            select(DailyCheckin.status, func.count())
            .where(DailyCheckin.day == day, DailyCheckin.public)
            .group_by(DailyCheckin.status)
        ).all()
    )
    return {k: rows.get(k, 0) for k in CHECKIN_STATUSES}


@router.get("/daily", tags=["daily"], dependencies=[Depends(deep_page_limit)])
def daily(
    page: int = Query(1, ge=1, le=1000),
    per_page: int = Query(25, ge=1, le=50),
    viewer: User | None = Depends(optional_user),
    db: DB = Depends(get_db),
) -> dict:
    d = today()
    q = question_for(db, d)
    rq = select(DailyResponse).where(DailyResponse.day == d, DailyResponse.visibility == VISIBLE)
    total = db.scalar(select(func.count()).select_from(rq.subquery())) or 0
    rows = db.scalars(rq.order_by(DailyResponse.created_at).offset((page - 1) * per_page).limit(per_page)).all()
    out: dict = {
        "day": d.isoformat(),
        "question": {"id": q.id, "text": q.text} if q else None,
        "number": q.id if q else None,
        "responses": public.page(
            [
                {
                    "id": str(r.id),
                    "author": public.author(r.user),
                    "body": r.body,
                    "created_at": r.created_at.isoformat(),
                }
                for r in rows
            ],
            page,
            per_page,
            total,
        ),
        "statuses": CHECKIN_STATUSES,
        "statistics": checkin_stats(db, d),
    }
    if viewer:
        ci = db.scalar(select(DailyCheckin).where(DailyCheckin.user_id == viewer.id, DailyCheckin.day == d))
        resp = db.scalar(select(DailyResponse).where(DailyResponse.user_id == viewer.id, DailyResponse.day == d))
        last = db.scalar(select(func.max(DailyCheckin.day)).where(DailyCheckin.user_id == viewer.id))
        out["mine"] = {
            "checkin": {"status": ci.status, "public": ci.public} if ci else None,
            # A moderator-hidden answer can't be edited or deleted: don't offer it as editable.
            "response": resp.body if resp and resp.visibility == VISIBLE else None,
            "response_hidden": bool(resp and resp.visibility != VISIBLE),
            "welcome_back": bool(last and (d - last).days > 30),
        }
    return out


@router.get("/daily/history", tags=["daily"])
def daily_history(days: int = Query(30, ge=1, le=365), db: DB = Depends(get_db)) -> list[dict]:
    d = today()
    day_list = [d - timedelta(days=i) for i in range(1, days + 1)]
    picked = questions_for(db, day_list)
    counts = dict(
        db.execute(
            select(DailyResponse.day, func.count())
            .where(DailyResponse.day >= day_list[-1], DailyResponse.day < d, DailyResponse.visibility == VISIBLE)
            .group_by(DailyResponse.day)
        ).all()
    )
    return [
        {"day": day.isoformat(), "question": q.text, "responses": counts.get(day, 0)}
        for day in day_list
        if (q := picked[day]) and counts.get(day)  # unanswered days have no fixed question: the pool may grow
    ]


@router.get("/daily/history/{day}", tags=["daily"], dependencies=[Depends(deep_page_limit)])
def daily_day(
    day: date,
    page: int = Query(1, ge=1, le=1000),
    per_page: int = Query(50, ge=1, le=100),
    db: DB = Depends(get_db),
) -> dict:
    if day > today():
        raise HTTPException(404, "The future is not yet available.")
    q = question_for(db, day)
    where = (DailyResponse.day == day, DailyResponse.visibility == VISIBLE)
    total = db.scalar(select(func.count()).select_from(DailyResponse).where(*where)) or 0
    rows = db.scalars(
        select(DailyResponse)
        .where(*where)
        .order_by(DailyResponse.created_at)
        .offset((page - 1) * per_page)
        .limit(per_page)
    ).all()
    items = [{"id": str(r.id), "author": public.author(r.user), "body": r.body} for r in rows]
    return {
        "day": day.isoformat(),
        # A past day nobody answered has no fixed question (history and feed skip it): don't invent one.
        "question": q.text if q and (total or day == today()) else None,
        "responses": public.page(items, page, per_page, total),
    }


class CheckinIn(BaseModel):
    status: str
    public: bool = True
    day: date | None = None  # the day the page showed; see same_day


class ResponseIn(BaseModel):
    body: str = Field(min_length=1, max_length=500, pattern=r"\S")
    day: date | None = None
    question_id: int | None = None  # the question the form showed: the rotation shifts when a question is added


def same_day(shown: date | None) -> date:
    """Today (UTC). A form shown before midnight must not land on the next day's question."""
    d = today()
    if shown is not None and shown != d:
        raise HTTPException(409, "A new day has started (UTC). Reload to see today's question.")
    return d


@router.put("/daily/checkin", tags=["daily"])
def checkin(body: CheckinIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    if not user.is_verified:  # the statistics are "real counts": unverified throwaways must not move them
        raise HTTPException(403, "Verify your email first.")
    if body.status not in CHECKIN_STATUSES:
        raise HTTPException(422, "Unknown biological status.")
    d = same_day(body.day)
    # Upsert: two parallel check-ins must not answer the loser with a unique violation (409).
    new = {"status": body.status, "public": body.public, "updated_at": datetime.now(UTC)}
    stmt = insert(DailyCheckin).values(user_id=user.id, day=d, **new)
    db.execute(stmt.on_conflict_do_update(index_elements=[DailyCheckin.user_id, DailyCheckin.day], set_=new))
    db.commit()
    return {"status": body.status, "public": body.public, "statistics": checkin_stats(db, d)}


@router.put("/daily/response", tags=["daily"])
def respond(body: ResponseIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    d = same_day(body.day)
    require_can_post(db, user, body.body, "daily", "wall_posts_per_hour")
    q = question_for(db, d)
    if q is None:
        raise HTTPException(404, "No daily question today.")
    if body.question_id is not None and body.question_id != q.id:
        raise HTTPException(409, "Today's question has changed. Reload to see it.")
    r = db.scalar(select(DailyResponse).where(DailyResponse.user_id == user.id, DailyResponse.day == d))
    if r is not None and r.visibility != VISIBLE:
        raise HTTPException(409, "Your answer for today was hidden by a Meatkeeper.")
    if r is None:
        db.add(DailyResponse(user_id=user.id, day=d, question_id=q.id, body=body.body.strip()))
    else:
        r.body = body.body.strip()
    db.commit()
    return {"message": "Response transmitted."}


@router.delete("/daily/response", tags=["daily"])
def delete_response(day: date, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    """Your own answer for a day: authors can take back anything they post."""
    r = db.scalar(select(DailyResponse).where(DailyResponse.user_id == user.id, DailyResponse.day == day))
    # A moderator-hidden answer stays as moderated, like replies and wall posts.
    if r is None or r.visibility != VISIBLE:
        raise HTTPException(404, "No response that day.")
    db.delete(r)
    db.commit()
    return {"message": "Response deleted."}


@router.get("/daily/statistics", tags=["daily"])
def daily_statistics(db: DB = Depends(get_db)) -> dict:
    return {"day": today().isoformat(), "statistics": checkin_stats(db, today())}


# ---------------------------------------------------------------- Manifesto
@router.get("/manifesto/statistics", tags=["manifesto"])
def manifesto_stats(viewer: User | None = Depends(optional_user), db: DB = Depends(get_db)) -> dict:
    n = db.scalar(select(func.count()).select_from(ManifestoSignature)) or 0
    out: dict = {"signatories": n}
    if viewer:
        out["signed"] = db.get(ManifestoSignature, viewer.id) is not None
    return out


@router.post("/manifesto/sign", tags=["manifesto"])
def sign(user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    if not user.is_verified:
        raise HTTPException(403, "Verify your email first.")
    if db.get(ManifestoSignature, user.id) is None:
        db.add(ManifestoSignature(user_id=user.id))
        award(db, user, "manifesto-signatory")
        db.commit()
    return manifesto_stats(user, db)


@router.delete("/manifesto/sign", tags=["manifesto"])
def unsign(user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    sig = db.get(ManifestoSignature, user.id)
    if sig:
        db.delete(sig)
        db.commit()
    return manifesto_stats(user, db)
