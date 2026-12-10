"""Small shared helpers: badges, signals, posting gate, audit."""

import logging
import secrets
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import regex
from fastapi import HTTPException
from sqlalchemy import Select, delete, exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import InstrumentedAttribute, Session, object_session

from app.core import ratelimit
from app.core.catalog import BADGES
from app.core.markdown import count_links
from app.models import AuditEvent, Notification, Reply, Thread, User, UserBadge, WallPost
from app.models._base import DELETED, VISIBLE
from app.services import settings as site_settings

log = logging.getLogger(__name__)
PATTERN_BUDGET_SECONDS = 0.2

# Signal kinds users can disable in preferences.
SIGNAL_KINDS = {"thread_reply", "wall_reply", "subscription", "guestbook", "moderation", "submission"}


def award(db: Session, user: User, key: str) -> None:
    assert key in BADGES
    # ON CONFLICT, not check-then-insert: two parallel first posts must not lose one of them to a unique violation.
    db.execute(insert(UserBadge).values(user_id=user.id, badge_key=key).on_conflict_do_nothing())


def signal(
    db: Session,
    user_id: uuid.UUID | None,
    kind: str,
    text: str,
    link: str | None = None,
    actor: User | None = None,
    thread_id: uuid.UUID | None = None,
) -> None:
    """thread_id: the thread a link points into, so forget_thread_signals finds the signal by key."""
    if user_id is None or (actor is not None and actor.id == user_id):
        return
    target = db.get(User, user_id)
    if target is None or target.status == "deleted":
        return
    if kind != "moderation" and target.profile and target.profile.signal_prefs.get(kind) is False:
        return
    db.add(Notification(user_id=user_id, kind=kind, text=text[:280], link=link, thread_id=thread_id))


ERASED = "[deleted]"


def forget_thread_signals(db: Session, *where) -> None:
    """Reply signals quote the thread's title and link to its slug: they go with the erased thread (call first)."""
    db.execute(delete(Notification).where(Notification.thread_id.in_(select(Thread.id).where(*where))))


def forget_wall_reply_signal(db: Session, w: WallPost) -> None:
    """A removed wall reply takes its "X replied to your transmission" notice along (call before changing it).

    The notice does not name the reply, so it stays while the same author has another visible reply there.
    """
    if not w.parent_id or not w.author:
        return
    others = exists().where(
        WallPost.parent_id == w.parent_id,
        WallPost.author_id == w.author_id,
        WallPost.id != w.id,
        WallPost.visibility == VISIBLE,
    )
    if db.scalar(select(others)):
        return
    parent = db.get(WallPost, w.parent_id)
    assert parent is not None
    db.execute(
        delete(Notification).where(
            Notification.user_id == parent.author_id,
            Notification.kind == "wall_reply",
            Notification.link == f"/wall/{parent.number}",
            Notification.text.startswith(f"{w.author.username} replied ", autoescape=True),
        )
    )


def erase(obj: Thread | Reply | WallPost) -> None:
    """Author deletion: the text is gone, not just hidden (privacy page). The row stays for numbering and threads."""
    obj.visibility = DELETED
    if isinstance(obj, Thread):
        db = object_session(obj)
        assert db is not None
        forget_thread_signals(db, Thread.id == obj.id)
        obj.title, obj.body_md, obj.body_html, obj.slug = ERASED, "", "", f"{obj.number}-deleted"
    elif isinstance(obj, Reply):
        obj.body_md, obj.body_html = "", ""
    else:
        db = object_session(obj)
        assert db is not None
        forget_wall_reply_signal(db, obj)
        obj.body = ERASED


def pick_random(db: Session, q: Select, number: InstrumentedAttribute[int]) -> Any:
    """A random row of q by its public number: two index lookups instead of sorting the whole table by random().

    shortcut: a row right after a gap in the numbering (removed rows) is likelier; fine for "somewhere weird"."""
    lo, hi = db.execute(select(func.min(number), func.max(number))).one()
    if lo is None:
        return None
    n = lo + secrets.randbelow(hi - lo + 1)
    return db.scalar(q.where(number >= n).order_by(number).limit(1)) or db.scalar(
        q.where(number < n).order_by(number.desc()).limit(1)
    )


REPLIES_PER_PAGE = 30  # the thread page's page size (GET /threads/{ref}/replies default)


def reply_positions(db: Session, thread_ids: set[uuid.UUID], reply_ids: set[uuid.UUID]) -> dict[uuid.UUID, int]:
    """1-based position of each reply in its thread, in the order the thread pages list them (one query)."""
    pos = select(
        Reply.id, func.row_number().over(partition_by=Reply.thread_id, order_by=(Reply.created_at, Reply.id)).label("n")
    )
    pos_q = pos.where(Reply.thread_id.in_(thread_ids)).subquery()
    return {rid: n for rid, n in db.execute(select(pos_q.c.id, pos_q.c.n).where(pos_q.c.id.in_(reply_ids)))}


def reply_urls(db: Session, replies: list[Reply]) -> dict[uuid.UUID, str]:
    """Links to replies on the thread page they appear on (one query): #r-<id> alone only works on page 1."""
    if not replies:
        return {}
    n = reply_positions(db, {r.thread_id for r in replies}, {r.id for r in replies})
    out = {}
    for r in replies:
        page = -(-n.get(r.id, 1) // REPLIES_PER_PAGE)
        out[r.id] = f"/meatspace/thread/{r.thread.slug}" + (f"?page={page}" if page > 1 else "") + f"#r-{r.id}"
    return out


def count_reply(thread: Thread, delta: int) -> None:
    """Change the visible-reply count in SQL, so concurrent replies cannot overwrite each other."""
    thread.reply_count = func.greatest(Thread.reply_count + delta, 0)


def audit(db: Session, actor: User | None, event: str, **details: object) -> None:
    db.add(AuditEvent(actor_id=actor.id if actor else None, event=event, details=details))


def require_can_post(
    db: Session, user: User, text: str, kind: str, per_hour_setting: str | None, urls: str = ""
) -> None:
    """Every write path for public user content goes through here.

    per_hour_setting=None: the caller applies its own rate limit."""
    if not user.is_verified:
        raise HTTPException(403, "Verify your email before transmitting. Unfortunately, trust is not a protocol.")
    if user.posting_restricted_until and user.posting_restricted_until > datetime.now(UTC):
        raise HTTPException(403, "Your posting is temporarily restricted by a Meatkeeper.")
    cfg = check_content(db, user, text, urls)
    if per_hour_setting:
        ratelimit.check(db, f"{kind}:{user.id}", int(cfg[per_hour_setting]), 3600)


def check_content(db: Session, user: User | None, text: str, urls: str = "") -> dict:
    """Maintenance, link and blocklist rules for any user-visible text, anonymous (user=None) included.

    urls: links with their own link rule (profile website/links); only the blocklist applies to them.
    Returns the site settings it read."""
    now = datetime.now(UTC)
    cfg = site_settings.get_all(db)
    staff = user is not None and user.is_staff
    if cfg["maintenance_mode"] and not staff:
        raise HTTPException(503, "Network in scheduled maintenance. Posting paused.")
    links = count_links(text)
    if links > int(cfg["max_links_per_post"]):
        raise HTTPException(422, "Too many links in one transmission.")
    # Anonymous guestbook entries are premoderated, so only members get the new-account link rule.
    new_account = user is not None and user.created_at > now - timedelta(days=int(cfg["new_account_link_days"]))
    if links and new_account and not staff:
        raise HTTPException(422, "New biological nodes cannot post links yet. Give it a day.")
    if blocked(cfg, f"{text} {urls}"):
        raise HTTPException(422, "This transmission matches a blocked pattern.")
    return cfg


def blocked(cfg: dict, text: str) -> bool:
    """Does text match one of the admin's blocked patterns?"""
    # One time budget for all patterns: an admin's slow pattern (e.g. .*.*=.*) must not hang posting for everyone.
    deadline = time.monotonic() + PATTERN_BUDGET_SECONDS
    for pattern in cfg["blocked_patterns"]:
        try:
            hit = regex.search(pattern, text, regex.IGNORECASE, timeout=max(0.001, deadline - time.monotonic()))
        except regex.error:
            continue
        except TimeoutError:
            # Skip only this pattern, loudly: refusing every long post would take posting down with it. The others still
            # run (each gets at least 1 ms, plenty for a normal pattern), so one bad pattern can't switch off the list.
            log.warning("blocked pattern %r ran out of time; fix or remove it in the admin settings", pattern)
            continue
        if hit:
            return True
    return False
