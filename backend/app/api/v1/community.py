import re
import unicodedata
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, exists, func, literal, select, true, union_all
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session as DB
from sqlalchemy.orm import aliased, joinedload

from app.api.route import DBRoute
from app.api.v1.auth import client_ip, deep_page_limit, scan_limit
from app.auth.deps import current_user, optional_user
from app.core import ratelimit
from app.core.db import get_db, xact_lock
from app.core.markdown import render
from app.models import Bookmark, Channel, Profile, Reply, Thread, ThreadSubscription, User, WallPost
from app.models._base import DELETED, HIDDEN, VISIBLE
from app.schemas import public
from app.services import unread
from app.services.community import (
    REPLIES_PER_PAGE,
    count_reply,
    erase,
    pick_random,
    reply_positions,
    reply_urls,
    require_can_post,
    signal,
)

router = APIRouter(tags=["meatspace"], route_class=DBRoute)
DOUBLE_SUBMIT = timedelta(seconds=30)


def slugify(text: str, fallback: str = "thread", size: int = 60) -> str:
    s = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:size].rstrip("-") or fallback


class ThreadIn(BaseModel):
    channel: str = Field(max_length=40)
    # pattern \S on text fields: whitespace-only text would be saved as an empty post.
    title: str = Field(min_length=3, max_length=140, pattern=r"\S")
    body: str = Field(min_length=1, max_length=20000, pattern=r"\S")


class ThreadPatch(BaseModel):
    title: str | None = Field(None, min_length=3, max_length=140, pattern=r"\S")
    body: str | None = Field(None, min_length=1, max_length=20000, pattern=r"\S")


class ReplyIn(BaseModel):
    body: str = Field(min_length=1, max_length=20000, pattern=r"\S")
    quote_reply_id: uuid.UUID | None = None


class ReplyPatch(BaseModel):
    body: str = Field(min_length=1, max_length=20000, pattern=r"\S")


def visible_thread(db: DB, ref: str, viewer: User | None, any_channel: bool = False, lock: bool = False) -> Thread:
    """any_channel: also in a disabled channel (an author deleting their own thread).

    lock: for an author's edit or delete, so a moderator hiding it at the same moment is seen and not undone.
    """
    q = select(Thread).with_for_update(of=Thread, key_share=True) if lock else select(Thread)
    try:
        tid = uuid.UUID(ref)
    except ValueError:
        tid = None
    # Only the canonical form is an id: UUID() also takes 32 bare hex characters, which a slug can be.
    q = q.where(Thread.id == tid) if tid and str(tid) == ref.lower() else q.where(Thread.slug == ref)
    t = db.scalar(q)
    staff = bool(viewer and viewer.is_staff)
    # A disabled channel is closed to members entirely (listings already hide it): no reading, replying or reacting.
    closed = t is not None and not t.channel.enabled and not any_channel
    if t is None or t.visibility == DELETED or (not staff and (t.visibility == HIDDEN or closed)):
        raise HTTPException(404, "Thread not found. The human responsible has gone for coffee.")
    return t


def own_or_404(obj, user: User) -> None:
    if obj.author_id != user.id:
        # 404, not 403: don't confirm existence of others' editable content.
        raise HTTPException(404, "Not found.")


@router.get("/channels")
def channels(
    unread_counts: bool = False, viewer: User | None = Depends(optional_user), db: DB = Depends(get_db)
) -> list[dict]:
    """unread_counts: also each channel's unread threads for the signed-in viewer (only pages that show them ask)."""
    rows = db.scalars(select(Channel).where(Channel.enabled).order_by(Channel.position)).all()
    stats = dict(
        db.execute(
            select(Thread.channel_id, func.count()).where(Thread.visibility == VISIBLE).group_by(Thread.channel_id)
        ).all()
    )
    # Per channel, one backward step on ix_threads_channel_activity instead of sorting every thread.
    last = (
        select(Thread.title, Thread.slug, Thread.last_activity_at)
        .where(Thread.channel_id == Channel.id, Thread.visibility == VISIBLE)
        .order_by(Thread.last_activity_at.desc())
        .limit(1)
        .lateral()
    )
    latest = {
        cid: {"title": title, "slug": slug, "last_activity_at": at.isoformat()}
        for cid, title, slug, at in db.execute(
            select(Channel.id, last.c.title, last.c.slug, last.c.last_activity_at)
            .join(last, true())
            .where(Channel.enabled)
        )
    }
    out = [
        {
            "slug": c.slug,
            "name": c.name,
            "description": c.description,
            "thread_count": stats.get(c.id, 0),
            "latest": latest.get(c.id),
        }
        for c in rows
    ]
    if viewer and unread_counts:  # per member: fine, API responses are never cached (main.py)
        counts = unread.channel_counts(db, viewer)
        for c, item in zip(rows, out, strict=True):
            item["unread_threads"] = counts.get(c.id, 0)
    return out


@router.post("/channels/read")
def mark_all_read(user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    unread.mark_channels(db, user, unread.all_channel_ids(db))
    db.commit()
    return {"message": "Everything marked as read."}


@router.post("/channels/{slug}/read")
def mark_channel_read(slug: str, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    c = db.scalar(select(Channel).where(Channel.slug == slug, Channel.enabled))
    if c is None:
        raise HTTPException(404, "This channel is currently experiencing an absence of meat.")
    unread.mark_channels(db, user, [c.id])
    db.commit()
    return {"message": f"{c.name} marked as read."}


@router.get("/channels/{slug}")
def channel(slug: str, db: DB = Depends(get_db)) -> dict:
    c = db.scalar(select(Channel).where(Channel.slug == slug, Channel.enabled))
    if c is None:
        raise HTTPException(404, "This channel is currently experiencing an absence of meat.")
    return {"slug": c.slug, "name": c.name, "description": c.description}


@router.get("/threads", dependencies=[Depends(deep_page_limit)])
def list_threads(
    channel: str | None = None,
    sort: Literal["activity", "newest", "oldest", "unanswered"] = "activity",
    author: str | None = None,
    page: int = Query(1, ge=1, le=10_000),
    per_page: int = Query(25, ge=1, le=50),
    viewer: User | None = Depends(optional_user),
    db: DB = Depends(get_db),
) -> dict:
    q = select(Thread).join(Channel).where(Thread.visibility == VISIBLE, Channel.enabled)
    if channel:
        q = q.where(Channel.slug == channel)
    if author:
        u = db.scalar(select(User).where(User.username_lower == author.lower()))
        if u is None or u.profile is None or not u.profile.show_activity:
            return public.page([], page, per_page, 0)
        q = q.where(Thread.author_id == u.id)
    if sort == "unanswered":
        q = q.where(Thread.reply_count == 0)
    order = {
        "activity": Thread.last_activity_at.desc(),
        "newest": Thread.created_at.desc(),
        "oldest": Thread.created_at.asc(),
        "unanswered": Thread.created_at.desc(),
    }[sort]
    # Pinned threads float only inside a single channel view.
    # Thread.id breaks ties: equal times must not swap places between pages.
    orders = [Thread.pinned.desc(), order, Thread.id] if channel else [order, Thread.id]
    rows, total = public.paginate(db, q, page, per_page, *orders)
    items = [public.thread(t) for t in rows]
    if viewer:
        states = unread.thread_states(db, viewer, [t.id for t in rows])
        for t, item in zip(rows, items, strict=True):
            item.update(states.get(t.id, {"new": False, "unread": 0}))
    return public.page(items, page, per_page, total)


@router.post("/threads", status_code=201)
def create_thread(body: ThreadIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    require_can_post(db, user, body.title + " " + body.body, "thread", "threads_per_hour")
    c = db.scalar(select(Channel).where(Channel.slug == body.channel, Channel.enabled))
    if c is None:
        raise HTTPException(422, "Unknown channel.")
    t = Thread(
        channel=c,
        author_id=user.id,
        title=body.title.strip(),
        body_md=body.body,
        body_html=render(body.body),
        slug=uuid.uuid4().hex,
    )
    db.add(t)
    db.flush()
    t.slug = f"{t.number}-{slugify(t.title)}"
    db.add(ThreadSubscription(user_id=user.id, thread_id=t.id))
    db.commit()
    return public.thread(t, full=True)


@router.get("/threads/random", dependencies=[Depends(scan_limit)])
def random_thread(db: DB = Depends(get_db)) -> dict:
    """For "Take me somewhere weird": any public thread, at random (no ranking)."""
    public_threads = select(Thread).join(Channel).where(Thread.visibility == VISIBLE, Channel.enabled)
    t = pick_random(db, public_threads, Thread.number)
    if t is None:
        raise HTTPException(404, "No discussions yet. A rare moment of human silence.")
    return {"slug": t.slug}


@router.get("/threads/{ref}")
def get_thread(ref: str, viewer: User | None = Depends(optional_user), db: DB = Depends(get_db)) -> dict:
    t = visible_thread(db, ref, viewer)
    out = public.thread(t, public.reactions_for(db, "thread", [t.id], viewer).get(t.id), full=True)
    if viewer:
        out["subscribed"] = bool(
            db.scalar(
                select(ThreadSubscription.id).where(
                    ThreadSubscription.user_id == viewer.id, ThreadSubscription.thread_id == t.id
                )
            )
        )
        out["bookmarked"] = bool(
            db.scalar(select(Bookmark.id).where(Bookmark.user_id == viewer.id, Bookmark.thread_id == t.id))
        )
        out["can_edit"] = viewer.id == t.author_id
    return out


@router.get("/threads/{ref}/unread")
def first_unread(ref: str, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    """Where "first unread" should land: the opening post, the first new reply, or else the latest reply."""
    t = visible_thread(db, ref, user)
    if unread.thread_states(db, user, [t.id])[t.id]["new"]:
        return {"page": 1, "anchor": "op"}
    r = unread.first_unread(db, user, t) or db.scalar(
        select(Reply)
        .where(Reply.thread_id == t.id, Reply.visibility == VISIBLE)
        .order_by(Reply.created_at.desc(), Reply.id.desc())
        .limit(1)
    )
    if r is None:
        return {"page": 1, "anchor": "op"}
    n = reply_positions(db, {t.id}, {r.id})[r.id]
    return {"page": -(-n // REPLIES_PER_PAGE), "anchor": f"r-{r.id}"}


@router.patch("/threads/{ref}")
def edit_thread(ref: str, body: ThreadPatch, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    t = visible_thread(db, ref, user, lock=True)
    own_or_404(t, user)
    if t.locked and not user.is_staff:
        raise HTTPException(409, "Thread is locked.")
    if body.title is None and body.body is None:
        raise HTTPException(422, "Nothing to change.")
    # The whole post as it will be, so links cannot be added an edit at a time past the per-post limit.
    require_can_post(db, user, (body.title or t.title) + " " + (body.body or t.body_md), "edit", "replies_per_hour")
    if body.title:
        t.title = body.title.strip()
    if body.body:
        t.body_md, t.body_html = body.body, render(body.body)
    t.edited_at = datetime.now(UTC)
    db.commit()
    return public.thread(t, full=True)


@router.delete("/threads/{ref}")
def delete_thread(ref: str, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    t = visible_thread(db, ref, user, any_channel=True, lock=True)
    own_or_404(t, user)
    erase(t)
    db.commit()
    return {"message": "Thread deleted."}


@router.get("/threads/{ref}/replies", dependencies=[Depends(deep_page_limit)])
def list_replies(
    ref: str,
    page: int = Query(1, ge=1, le=10_000),
    per_page: int = Query(REPLIES_PER_PAGE, ge=1, le=50),
    viewer: User | None = Depends(optional_user),
    db: DB = Depends(get_db),
) -> dict:
    t = visible_thread(db, ref, viewer)
    # Deleted/hidden replies remain as placeholders so quotes and numbering stay coherent.
    q = select(Reply.id).where(Reply.thread_id == t.id)
    # The page's ids first (index-only on ix_replies_thread_created_id): the author joins then run for this page only.
    ids, total = public.paginate(db, q, page, per_page, Reply.created_at, Reply.id)
    rows = db.scalars(select(Reply).where(Reply.id.in_(ids)).order_by(Reply.created_at, Reply.id)).all()
    rx = public.reactions_for(db, "reply", [r.id for r in rows], viewer)
    items = [public.reply(r, rx.get(r.id)) for r in rows]
    # Quotes of replies on another page link to that page, not page 1.
    on_page = {r.id for r in rows}
    quote_page: dict[uuid.UUID, int] = {}
    elsewhere = {r.quote_reply_id for r in rows if r.quote_reply_id and r.quote_reply_id not in on_page}
    if elsewhere:
        quote_page = {qid: -(-n // per_page) for qid, n in reply_positions(db, {t.id}, elsewhere).items()}
    for i, item in enumerate(items):
        item["position"] = (page - 1) * per_page + i + 1
        quoted = rows[i].quote_reply_id
        if quoted is not None and quoted in quote_page:
            item["quote_page"] = quote_page[quoted]
        item["can_edit"] = bool(viewer and rows[i].author_id == viewer.id and rows[i].visibility == VISIBLE)
    if viewer:  # flag what was new to this member, then count this page as read
        cutoff = unread.cutoff_for(db, viewer, t)
        for r, item in zip(rows, items, strict=True):
            item["new"] = r.created_at > cutoff and r.author_id != viewer.id and r.visibility == VISIBLE
        upto = max([t.created_at, *(r.created_at for r in rows)])
        # A reply on a later page with the very same time must stay unread: stop just short of it.
        last = rows[-1] if rows else None
        if (
            last is not None
            and last.created_at == upto
            and db.scalar(
                select(Reply.id).where(Reply.thread_id == t.id, Reply.created_at == upto, Reply.id > last.id).limit(1)
            )
        ):
            upto -= timedelta(microseconds=1)
        unread.mark_thread(db, viewer, t.id, upto)
        db.commit()
    return public.page(items, page, per_page, total)


@router.post("/threads/{ref}/replies", status_code=201)
def create_reply(ref: str, body: ReplyIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    t = visible_thread(db, ref, user)
    if t.locked and not user.is_staff:
        raise HTTPException(409, "Thread is locked. The conversation has achieved closure.")
    require_can_post(db, user, body.body, "reply", "replies_per_hour")
    # A double click or a retried request posts once: the same text again within seconds answers with the first.
    xact_lock(db, f"reply:{user.id}:{t.id}")
    same = db.scalar(
        select(Reply).where(
            Reply.thread_id == t.id,
            Reply.author_id == user.id,
            Reply.body_md == body.body,
            Reply.quote_reply_id.is_not_distinct_from(body.quote_reply_id),
            Reply.visibility == VISIBLE,
            Reply.created_at > datetime.now(UTC) - DOUBLE_SUBMIT,
        )
    )
    if same is not None:
        return public.reply(same)
    if body.quote_reply_id and not db.scalar(
        select(Reply.id).where(Reply.id == body.quote_reply_id, Reply.thread_id == t.id)
    ):
        raise HTTPException(422, "Quoted reply is not in this thread.")
    r = Reply(
        thread_id=t.id,
        author_id=user.id,
        body_md=body.body,
        body_html=render(body.body),
        quote_reply_id=body.quote_reply_id,
    )
    db.add(r)
    count_reply(t, +1)
    db.flush()  # the link needs the reply's position in the thread
    # The saved reply's own time, never earlier: unread counts skip threads whose last activity is before a read mark.
    t.last_activity_at = func.greatest(Thread.last_activity_at, r.created_at)
    link = reply_urls(db, [r])[r.id]
    # A staff reply in a hidden thread or closed channel must not send members a link they cannot open.
    notify = t.visibility == VISIBLE and t.channel.enabled
    # The author hears through their subscription too (made with the thread), so Unsubscribe silences them as well.
    # One query loads every subscriber with their profile; signal()'s db.get then hits the identity map.
    subscribers = db.scalars(
        select(User)
        .join(ThreadSubscription, ThreadSubscription.user_id == User.id)
        .where(ThreadSubscription.thread_id == t.id)
    ).all()
    for sub in subscribers if notify else ():
        if sub.id == t.author_id:
            signal(db, sub.id, "thread_reply", f"{user.username} replied to “{t.title}”", link, user, t.id)
        else:
            signal(db, sub.id, "subscription", f"New reply in “{t.title}”", link, user, t.id)
    # Insert-or-nothing: two quick replies would otherwise both add it, and the second reply would be lost to a 409.
    stmt = insert(ThreadSubscription).values(user_id=user.id, thread_id=t.id)
    db.execute(stmt.on_conflict_do_nothing(index_elements=[ThreadSubscription.user_id, ThreadSubscription.thread_id]))
    db.commit()
    return public.reply(r)


@router.patch("/replies/{reply_id}")
def edit_reply(
    reply_id: uuid.UUID, body: ReplyPatch, user: User = Depends(current_user), db: DB = Depends(get_db)
) -> dict:
    r = db.get(Reply, reply_id, with_for_update={"of": Reply, "key_share": True})  # a moderator's hide wins
    if r is None or r.visibility != VISIBLE:
        raise HTTPException(404, "Not found.")
    own_or_404(r, user)
    visible_thread(db, str(r.thread_id), user)  # no edits inside hidden/deleted threads or disabled channels
    if r.thread.locked and not user.is_staff:
        raise HTTPException(409, "Thread is locked.")
    require_can_post(db, user, body.body, "edit", "replies_per_hour")
    r.body_md, r.body_html, r.edited_at = body.body, render(body.body), datetime.now(UTC)
    db.commit()
    return public.reply(r)


@router.delete("/replies/{reply_id}")
def delete_reply(reply_id: uuid.UUID, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    # Row lock: two parallel deletes (or a moderator hide) must not both decrement reply_count.
    r = db.get(Reply, reply_id, with_for_update={"of": Reply})  # OF: author/profile are outer-joined
    # A moderator-hidden reply stays as moderated (same as hidden threads and wall posts): authors can't delete it away.
    if r is None or r.visibility != VISIBLE:
        raise HTTPException(404, "Not found.")
    own_or_404(r, user)
    count_reply(r.thread, -1)
    erase(r)
    db.commit()
    return {"message": "Reply deleted."}


@router.put("/threads/{ref}/subscription")
def subscribe(ref: str, on: bool = True, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    if on and not user.is_verified:
        raise HTTPException(403, "Verify your email first.")
    t = visible_thread(db, ref, user)
    # Insert-or-nothing: a double click must not lose the second request to a unique violation (409).
    mine = {"user_id": user.id, "thread_id": t.id}
    if on:
        db.execute(insert(ThreadSubscription).values(**mine).on_conflict_do_nothing())
    else:
        db.execute(delete(ThreadSubscription).filter_by(**mine))
    db.commit()
    return {"subscribed": on}


@router.put("/threads/{ref}/bookmark")
def bookmark(ref: str, on: bool = True, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    t = visible_thread(db, ref, user)
    if on:  # insert-or-nothing, as subscribe()
        db.execute(insert(Bookmark).values(user_id=user.id, thread_id=t.id).on_conflict_do_nothing())
    else:
        db.execute(delete(Bookmark).where(Bookmark.user_id == user.id, Bookmark.thread_id == t.id))
    db.commit()
    return {"bookmarked": on}


@router.get("/me/bookmarks")
def my_bookmarks(
    page: int = Query(1, ge=1, le=500),
    per_page: int = Query(50, ge=1, le=100),
    user: User = Depends(current_user),
    db: DB = Depends(get_db),
) -> dict:
    q = (
        select(Thread)
        .join(Bookmark, Bookmark.thread_id == Thread.id)
        .join(Channel)
        .where(Bookmark.user_id == user.id, Thread.visibility == VISIBLE, Channel.enabled)
    )
    rows, total = public.paginate(db, q, page, per_page, Bookmark.created_at.desc())
    return public.page([public.thread(t) for t in rows], page, per_page, total)


@router.get("/search")
def search(
    request: Request,
    q: str = Query(min_length=2, max_length=120),
    kind: Literal["all", "threads", "replies", "wall", "profiles"] = "all",
    channel: str | None = None,
    since: date | None = None,
    until: date | None = None,
    page: int = Query(1, ge=1, le=200),
    per_page: int = Query(20, ge=1, le=50),
    db: DB = Depends(get_db),
) -> dict:
    # Full-text search is the most expensive anonymous query; per-IP cap. (The check commits; search only reads.)
    ratelimit.check(db, f"search:{client_ip(request)}", 30, 60)
    tsq = func.websearch_to_tsquery("english", q)
    parts = []

    def dated(col):
        conds = []
        if since:
            conds.append(col >= datetime.combine(since, datetime.min.time(), UTC))
        if until:
            conds.append(col < datetime.combine(until, datetime.max.time(), UTC))
        return conds

    chan_cond = [Channel.slug == channel] if channel else []
    parent = aliased(WallPost)

    def cols(kind_, id_, at, rank):
        # Every part labels its columns: with a single kind the union has only that part to take names from.
        return literal(kind_).label("kind"), id_.label("id"), at.label("at"), rank.label("rank")

    if kind in ("all", "threads"):
        parts.append(
            select(*cols("thread", Thread.id, Thread.created_at, func.ts_rank(Thread.search, tsq)))
            .join(Channel)
            .where(
                Thread.search.op("@@")(tsq),
                Thread.visibility == VISIBLE,
                Channel.enabled,
                *chan_cond,
                *dated(Thread.created_at),
            )
        )
    if kind in ("all", "replies"):
        parts.append(
            select(*cols("reply", Reply.id, Reply.created_at, func.ts_rank(Reply.search, tsq)))
            .join(Thread, Thread.id == Reply.thread_id)
            .join(Channel)
            .where(
                Reply.search.op("@@")(tsq),
                Reply.visibility == VISIBLE,
                Thread.visibility == VISIBLE,
                Channel.enabled,
                *chan_cond,
                *dated(Reply.created_at),
            )
        )
    if kind in ("all", "wall") and not channel:
        parts.append(
            select(*cols("wall", WallPost.id, WallPost.created_at, func.ts_rank(WallPost.search, tsq))).where(
                WallPost.search.op("@@")(tsq),
                WallPost.visibility == VISIBLE,
                ~exists().where(parent.id == WallPost.parent_id, parent.visibility != VISIBLE),  # reply to removed post
                *dated(WallPost.created_at),
            )
        )
    if kind in ("all", "profiles") and not channel:
        parts.append(  # a small fixed rank: a name or bio match is weaker than a full-text match in a post
            select(*cols("profile", User.id, User.created_at, literal(0.01)))
            .join(Profile)
            .where(
                User.status == "active",
                Profile.in_directory,
                User.email_verified_at.is_not(None),
                User.username.icontains(q, autoescape=True)
                | Profile.bio.icontains(q, autoescape=True)
                | Profile.display_name.icontains(q, autoescape=True),
                *dated(User.created_at),
            )
        )
    if not parts:  # e.g. kind=wall with a channel: wall posts have no channel
        return public.page([], page, per_page, 0)
    u = union_all(*parts).subquery()
    # One pass: the window count rides along with the page instead of ranking every match a second time.
    rows = db.execute(
        select(u.c.kind, u.c.id, func.count().over())
        .order_by(u.c.rank.desc(), u.c.at.desc(), u.c.id)
        .offset((page - 1) * per_page)
        .limit(per_page)
    ).all()
    total = rows[0][2] if rows else 0
    if not rows and page > 1:  # past the last page: still report how many there are
        total = db.scalar(select(func.count()).select_from(u)) or 0
    hits = [(k, id_) for k, id_, _n in rows]
    # One IN query per kind instead of one lookup per hit.
    loaders: dict[str, tuple[Any, list]] = {
        "thread": (Thread, []),
        "reply": (Reply, [joinedload(Reply.thread)]),
        "wall": (WallPost, []),
        "profile": (User, []),
    }
    objs: dict[tuple[str, uuid.UUID], Any] = {}
    for kind_, (model, opts) in loaders.items():
        ids = [id_ for k, id_ in hits if k == kind_]
        if ids:
            objs.update(
                {(kind_, o.id): o for o in db.scalars(select(model).where(model.id.in_(ids)).options(*opts)).unique()}
            )
    urls = reply_urls(db, [o for (k, _), o in objs.items() if k == "reply"])
    items = []
    for kind_, id_ in hits:
        if kind_ == "thread":
            t = objs[(kind_, id_)]
            items.append(
                {
                    "kind": "thread",
                    "title": t.title,
                    "url": f"/meatspace/thread/{t.slug}",
                    "excerpt": t.body_md[:200],
                    "at": t.created_at.isoformat(),
                    "channel": t.channel.slug,
                }
            )
        elif kind_ == "reply":
            r = objs[(kind_, id_)]
            items.append(
                {
                    "kind": "reply",
                    "title": f"Re: {r.thread.title}",
                    "url": urls[r.id],
                    "excerpt": r.body_md[:200],
                    "at": r.created_at.isoformat(),
                    "channel": r.thread.channel.slug,
                }
            )
        elif kind_ == "wall":
            w = objs[(kind_, id_)]
            items.append(
                {
                    "kind": "wall",
                    "title": f"Transmission #{w.number}",
                    "url": f"/wall/{w.number}",
                    "excerpt": w.body[:200],
                    "at": w.created_at.isoformat(),
                }
            )
        else:
            usr = objs[(kind_, id_)]
            items.append(
                {
                    "kind": "profile",
                    "title": usr.username,
                    "url": f"/meat/{usr.username}",
                    "excerpt": usr.profile.bio or "",
                    "at": usr.created_at.isoformat(),
                }
            )
    return public.page(items, page, per_page, total)
