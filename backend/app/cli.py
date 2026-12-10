"""Operator commands.

python -m app.cli init         # default channels, daily questions, settings (idempotent, no fake content)
python -m app.cli create-admin # interactive; prompts for credentials
python -m app.cli seed-dev     # DEMONSTRATION data, refuses to run in production
python -m app.cli prune        # hourly: drop expired sessions/tokens/rate-limit hits, 90-day-old notifications,
                               #         closed moderation records and audit events older than 12 months, redundant
                               #         read markers and never-verified accounts older than 7 days; lift ended
                               #         suspensions
"""

import getpass
import sys
from datetime import UTC, datetime, timedelta

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import Executable, delete, exists, select, update

from app.api.v1.auth import USERNAME_RE, Email
from app.core import ratelimit
from app.core.catalog import CHANNELS, DAILY_QUESTIONS, SYSTEM_NAME_PREFIXES
from app.core.config import get_settings
from app.core.db import SessionLocal, affected
from app.core.markdown import render
from app.core.security import hash_password
from app.models import (
    Appeal,
    ArchiveEntry,
    AuditEvent,
    AuthToken,
    Channel,
    ChannelRead,
    DailyQuestion,
    GuestbookEntry,
    ModerationAction,
    Notification,
    Profile,
    Report,
    Session,
    Thread,
    ThreadRead,
    ThreadSubscription,
    User,
    WallPost,
    WebringSite,
)
from app.models._base import DELETED
from app.moderation.targets import owned_ids


def init() -> None:
    with SessionLocal() as db:
        for pos, (slug, name, desc) in enumerate(CHANNELS):
            if not db.scalar(select(Channel.id).where(Channel.slug == slug)):
                db.add(Channel(slug=slug, name=name, description=desc, position=pos))
        existing = set(db.scalars(select(DailyQuestion.text)))
        for q in DAILY_QUESTIONS:
            if q not in existing:
                db.add(DailyQuestion(text=q))
        db.commit()
    print("Network initialized: channels and daily questions are in place. The community starts empty.")


NOTIFICATION_DAYS = timedelta(days=90)
# Never-verified accounts can't post; after this they are removed so the username is free again (privacy page).
UNVERIFIED_DAYS = timedelta(days=7)
# A guestbook IP hash only stops the same message twice in one day; after that it is dropped (privacy page).
GUESTBOOK_IP_DAYS = timedelta(days=2)
# The privacy page promises this. Open reports and appeals are kept until someone handles them.
MODERATION_DAYS = timedelta(days=365)
# Admin and security events (role changes, settings, account deletions): as long as moderation records.
AUDIT_DAYS = timedelta(days=365)
# Stale accounts are deleted this many per transaction: a spam wave can't make one statement hit the timeout.
PRUNE_BATCH = 500


def prune() -> None:
    """Each step commits on its own, so one slow step cannot roll back the others."""
    now = datetime.now(UTC)
    with SessionLocal() as db:

        def step(stmt: Executable) -> int:
            n = affected(db, stmt)
            db.commit()
            return n

        s = step(delete(Session).where(Session.expires_at <= now))
        # Used tokens stay until they expire, so a second click on a verify link can say "already verified".
        t = step(delete(AuthToken).where(AuthToken.expires_at <= now))
        r = ratelimit.prune(db, now)
        db.commit()
        n = step(delete(Notification).where(Notification.created_at < now - NOTIFICATION_DAYS))
        old = now - MODERATION_DAYS
        # Not while the member is still suspended or restricted: whoever reads their appeal needs the history.
        sanctioned = select(User.id).where((User.status == "suspended") | (User.posting_restricted_until > now))
        m = step(
            delete(ModerationAction).where(
                ModerationAction.created_at < old,
                ModerationAction.target_id.not_in(sanctioned),
                ModerationAction.target_id.not_in(owned_ids(sanctioned)),
            ),
        )
        m += step(
            delete(Report).where(
                Report.created_at < old,
                Report.status != "open",
                Report.target_id.not_in(sanctioned),
                Report.target_id.not_in(owned_ids(sanctioned)),
            ),
        )
        m += step(
            delete(Appeal).where(Appeal.created_at < old, Appeal.status != "open", Appeal.user_id.not_in(sanctioned)),
        )
        a = step(delete(AuditEvent).where(AuditEvent.created_at < now - AUDIT_DAYS))
        # A read marker matters only while it says more than the channel's "mark as read" (services.unread._cutoff),
        # and never for an erased thread. Dropping others could make old threads unread again, so they stay.
        covered = exists().where(
            ChannelRead.user_id == ThreadRead.user_id,
            ChannelRead.channel_id == Thread.channel_id,
            ChannelRead.read_at >= ThreadRead.read_at,
            (Thread.moved_at.is_(None)) | (ChannelRead.read_at >= Thread.moved_at),
        )
        tr = step(delete(ThreadRead).where(Thread.id == ThreadRead.thread_id, (Thread.visibility == DELETED) | covered))
        # Otherwise an ended suspension is only lifted when the user next makes a request; until then they stay hidden.
        u = step(
            update(User)
            .where(User.status == "suspended", User.suspended_until <= now)
            .values(status="active", suspended_until=None),
        )
        g = step(
            update(GuestbookEntry)
            .where(GuestbookEntry.created_at < now - GUESTBOOK_IP_DAYS, GuestbookEntry.ip_hash.is_not(None))
            .values(ip_hash=None),
        )
        # Foreign keys to users all CASCADE or SET NULL, so this can't orphan anything.
        stale = select(User.id).where(
            User.email_verified_at.is_(None),
            User.status == "active",
            User.role == "member",
            User.created_at < now - UNVERIFIED_DAYS,
        )
        v = 0
        while batch := step(delete(User).where(User.id.in_(stale.limit(PRUNE_BATCH).scalar_subquery()))):
            v += batch
    print(
        f"Pruned {s} expired sessions, {t} spent tokens, {r} rate-limit hits, {n} old notifications, "
        f"{m} old moderation records, {a} old audit events, {tr} redundant read markers, "
        f"{v} never-verified accounts, {g} guestbook IP hashes; lifted {u} ended suspensions."
    )


def create_admin() -> None:
    username = input("Username: ").strip()
    if not USERNAME_RE.fullmatch(username):
        sys.exit("Invalid username (3–24 chars: letters, digits, _ or -).")
    if username.lower().startswith(SYSTEM_NAME_PREFIXES):
        sys.exit("Usernames starting with meat_ or deleted_ are reserved.")
    email = input("Email: ").strip()
    try:
        TypeAdapter(Email).validate_python(email)
    except ValidationError:
        sys.exit("Invalid email address (plain ASCII, e.g. you@example.com).")
    password = getpass.getpass("Password (10+ chars): ")
    if len(password) < 10 or password != getpass.getpass("Repeat password: "):
        sys.exit("Passwords must match and be at least 10 characters.")
    with SessionLocal() as db:
        if db.scalar(
            select(User.id).where((User.username_lower == username.lower()) | (User.email_lower == email.lower()))
        ):
            sys.exit("A user with that username or email already exists.")
        u = User(
            username=username,
            username_lower=username.lower(),
            email=email,
            email_lower=email.lower(),
            password_hash=hash_password(password),
            role="admin",
            email_verified_at=datetime.now(UTC),
        )
        u.profile = Profile(avatar={"seed": username.lower()})
        db.add(u)
        db.commit()
        print(f"Network Operator {username} ({u.meat_id}) created.")


def seed_dev() -> None:
    s = get_settings()
    if s.is_prod:
        sys.exit("Refusing to seed demonstration data in production.")
    init()
    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.username_lower == "demo_kernelpanic")):
            print("Demo data already present.")
            return
        users = []
        for name, cls in [
            ("demo_KernelPanic", "Legacy Human"),
            ("demo_null", "Sysadmin"),
            ("demo_coffee", "Caffeine-Optimised Human"),
        ]:
            u = User(
                username=name,
                username_lower=name.lower(),
                email=f"{name.lower()}@example.invalid",
                email_lower=f"{name.lower()}@example.invalid",
                password_hash=hash_password("demo-password-123"),
                email_verified_at=datetime.now(UTC),
            )
            u.profile = Profile(
                avatar={"seed": name.lower()},
                human_class=cls,
                bio="[DEMONSTRATION DATA] This account exists only in development.",
                firmware="AnxietyOS 4.2 LTS",
                motivation="Mortgage",
            )
            db.add(u)
            users.append(u)
        db.flush()
        ch = db.scalars(select(Channel).where(Channel.slug == "production-is-down")).one()
        body = "[DEMONSTRATION DATA]\n\nIt was DNS. It is always DNS."
        t = Thread(
            channel_id=ch.id,
            author_id=users[0].id,
            title="[DEMO] DNS. It's always DNS.",
            body_md=body,
            body_html=render(body),
            slug="demo-dns",
        )
        db.add(t)
        db.flush()
        db.add(ThreadSubscription(user_id=users[0].id, thread_id=t.id))  # as create_thread does: replies notify it
        db.add(
            WallPost(
                author_id=users[1].id,
                body="[DEMO] Spent three hours automating a task that takes four minutes and happens once a year.",
            )
        )
        db.add(
            ArchiveEntry(
                title="[DEMO] The first website",
                description="Demonstration archive entry.",
                url="https://info.cern.ch/",
                category="internet-archaeology",
                status="approved",
            )
        )
        db.add(
            WebringSite(
                slug="demo-site",
                name="[DEMO] Example Site",
                description="Demonstration webring entry.",
                url="https://example.org/",
                category="weird",
                status="approved",
            )
        )
        db.commit()
    print("Demonstration data seeded. Password for demo_* accounts: demo-password-123")


if __name__ == "__main__":
    cmds = {"init": init, "create-admin": create_admin, "seed-dev": seed_dev, "prune": prune}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    cmds[sys.argv[1]]()
