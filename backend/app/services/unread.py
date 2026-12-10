"""Forum-style read tracking: what a member has not read yet in Meatspace.

A thread is read up to the latest of: the member's own read marker for it, their "mark channel as read" time, and
the moment they joined (so a new member does not start with the whole archive unread). Only other people's visible
posts count: your own replies never make a thread unread.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, case, exists, func, literal, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Channel, ChannelRead, Reply, Thread, ThreadRead, User
from app.models._base import VISIBLE


def _cutoff(user: User) -> Any:
    # A channel marked read before the thread moved in says nothing about it (the NULL from case() is skipped).
    channel_mark = case((ChannelRead.read_at < Thread.moved_at, None), else_=ChannelRead.read_at)
    # greatest() skips NULLs, so a missing marker falls back to the others.
    return func.greatest(ThreadRead.read_at, channel_mark, literal(user.created_at))


def _joined(q: Any, user: User) -> Any:
    return q.outerjoin(ThreadRead, and_(ThreadRead.thread_id == Thread.id, ThreadRead.user_id == user.id)).outerjoin(
        ChannelRead, and_(ChannelRead.channel_id == Thread.channel_id, ChannelRead.user_id == user.id)
    )


def _by_others(col: Any, user: User) -> Any:
    return col.is_distinct_from(user.id)  # NULL (a deleted author) counts as someone else


def thread_states(db: Session, user: User, thread_ids: list[uuid.UUID]) -> dict[uuid.UUID, dict]:
    """{thread id: {"new": never opened and started by someone else since the cutoff, "unread": new replies}}."""
    if not thread_ids:
        return {}
    base = _joined(
        select(Thread.id, Thread.created_at, Thread.author_id, _cutoff(user).label("cutoff")),
        user,
    )
    t = base.where(Thread.id.in_(thread_ids)).subquery()
    new = and_(t.c.created_at > t.c.cutoff, _by_others(t.c.author_id, user))  # opening it marks at least created_at
    rows = db.execute(
        select(t.c.id, new, func.count(Reply.id))
        .outerjoin(
            Reply,
            and_(
                Reply.thread_id == t.c.id,
                Reply.created_at > t.c.cutoff,
                Reply.visibility == VISIBLE,
                _by_others(Reply.author_id, user),
            ),
        )
        .group_by(t.c.id, t.c.created_at, t.c.cutoff, t.c.author_id)
    )
    return {tid: {"new": bool(is_new), "unread": n} for tid, is_new, n in rows}


def channel_counts(db: Session, user: User) -> dict[uuid.UUID, int]:
    """Unread threads per channel."""
    cutoff = _cutoff(user)
    unread_reply = exists().where(
        Reply.thread_id == Thread.id,
        Reply.created_at > cutoff,
        Reply.visibility == VISIBLE,
        _by_others(Reply.author_id, user),
    )
    new = and_(Thread.created_at > cutoff, _by_others(Thread.author_id, user))
    # Activity after the cutoff is needed for either (create_reply bumps it): most threads stop here, before the EXISTS.
    q = _joined(select(Thread.channel_id, func.count()), user).where(
        Thread.visibility == VISIBLE, Thread.last_activity_at > cutoff, or_(new, unread_reply)
    )
    return {cid: n for cid, n in db.execute(q.group_by(Thread.channel_id))}


def cutoff_for(db: Session, user: User, thread: Thread) -> datetime:
    marks = db.execute(
        select(
            select(ThreadRead.read_at)
            .where(ThreadRead.user_id == user.id, ThreadRead.thread_id == thread.id)
            .scalar_subquery(),
            select(ChannelRead.read_at)
            .where(ChannelRead.user_id == user.id, ChannelRead.channel_id == thread.channel_id)
            .scalar_subquery(),
        )
    ).one()
    thread_mark, channel_mark = marks
    if channel_mark and thread.moved_at and channel_mark < thread.moved_at:  # same rule as _cutoff
        return max(m for m in (thread_mark, user.created_at) if m is not None)
    return max(m for m in (thread_mark, channel_mark, user.created_at) if m is not None)


def first_unread(db: Session, user: User, thread: Thread) -> Reply | None:
    cutoff = cutoff_for(db, user, thread)
    return db.scalar(
        select(Reply)
        .where(
            Reply.thread_id == thread.id,
            Reply.created_at > cutoff,
            Reply.visibility == VISIBLE,
            _by_others(Reply.author_id, user),
        )
        .order_by(Reply.created_at, Reply.id)
        .limit(1)
    )


def mark_thread(db: Session, user: User, thread_id: uuid.UUID, upto: datetime) -> None:
    """Read up to `upto`; never moves the marker back (an older page viewed later)."""
    stmt = insert(ThreadRead).values(user_id=user.id, thread_id=thread_id, read_at=upto)
    db.execute(
        stmt.on_conflict_do_update(
            index_elements=[ThreadRead.user_id, ThreadRead.thread_id],
            set_={"read_at": func.greatest(ThreadRead.read_at, stmt.excluded.read_at)},
        )
    )


def mark_channels(db: Session, user: User, channel_ids: list[uuid.UUID]) -> None:
    if not channel_ids:
        return
    # shortcut: a reply saved in the same few milliseconds as the click can be marked read unseen. Backdating the
    # mark would fix that but leave posts the member just saw unread; revisit only if members report missed replies.
    now = datetime.now(UTC)
    stmt = insert(ChannelRead).values([{"user_id": user.id, "channel_id": c, "read_at": now} for c in channel_ids])
    db.execute(
        stmt.on_conflict_do_update(index_elements=[ChannelRead.user_id, ChannelRead.channel_id], set_={"read_at": now})
    )


def all_channel_ids(db: Session) -> list[uuid.UUID]:
    # Disabled channels too: one re-enabled later must not come back with everything unread.
    return list(db.scalars(select(Channel.id)))


def keep_on_move(db: Session, thread_id: uuid.UUID, old_channel_id: uuid.UUID) -> None:
    """Before a thread changes channel: what readers had read through the old channel's marker stays read."""
    old = select(ChannelRead.user_id, literal(thread_id), ChannelRead.read_at).where(
        ChannelRead.channel_id == old_channel_id
    )
    stmt = insert(ThreadRead).from_select(["user_id", "thread_id", "read_at"], old)
    db.execute(
        stmt.on_conflict_do_update(
            index_elements=[ThreadRead.user_id, ThreadRead.thread_id],
            set_={"read_at": func.greatest(ThreadRead.read_at, stmt.excluded.read_at)},
        )
    )
