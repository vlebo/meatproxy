import uuid
from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models._base import VISIBLE, created_at, utcnow, uuid_pk
from app.models.identity import User

REVIEW_CHECK = "status in ('pending','approved','rejected','hidden')"


class GuestbookEntry(Base):
    """profile_user_id NULL => the site guestbook; otherwise a personal Meat ID guestbook."""

    __tablename__ = "guestbook_entries"
    __table_args__ = (CheckConstraint(REVIEW_CHECK, name="gb_status"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    number: Mapped[int] = mapped_column(Integer, Identity(start=1), unique=True, nullable=False)
    profile_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    name: Mapped[str] = mapped_column(String(48), nullable=False)
    location: Mapped[str | None] = mapped_column(String(48))
    message: Mapped[str] = mapped_column(String(1000), nullable=False)
    website: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(10), default="pending", nullable=False, index=True)
    ip_hash: Mapped[str | None] = mapped_column(String(24))
    created_at: Mapped[datetime] = created_at()

    author: Mapped[User | None] = relationship(foreign_keys=[author_id], lazy="joined")


class DailyQuestion(Base):
    __tablename__ = "daily_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    text: Mapped[str] = mapped_column(String(240), unique=True, nullable=False)
    # Admin override: pin a question to a specific UTC date.
    scheduled_for: Mapped[date | None] = mapped_column(Date, unique=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class DailyResponse(Base):
    __tablename__ = "daily_responses"
    __table_args__ = (
        UniqueConstraint("user_id", "day"),
        CheckConstraint("visibility in ('visible','hidden','deleted')", name="dr_visibility"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    day: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("daily_questions.id"), index=True)
    body: Mapped[str] = mapped_column(String(500), nullable=False)
    visibility: Mapped[str] = mapped_column(String(8), default=VISIBLE, nullable=False)
    created_at: Mapped[datetime] = created_at()

    user: Mapped[User] = relationship(lazy="joined")


class ArchiveEntry(Base):
    __tablename__ = "archive_entries"
    __table_args__ = (CheckConstraint(REVIEW_CHECK, name="archive_status"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    number: Mapped[int] = mapped_column(Integer, Identity(start=1), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    commentary: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(String(500))
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    submitter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    credit_submitter: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="pending", nullable=False, index=True)
    created_at: Mapped[datetime] = created_at()

    submitter: Mapped[User | None] = relationship(lazy="joined")


class Quote(Base):
    """MeatQuotes: Bash.org-style funny conversations. Pre-approved: quotes often contain names to scrub."""

    __tablename__ = "quotes"
    __table_args__ = (CheckConstraint(REVIEW_CHECK, name="quote_status"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    number: Mapped[int] = mapped_column(Integer, Identity(start=1), unique=True, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    context: Mapped[str | None] = mapped_column(String(140))
    submitter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    credit_submitter: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="pending", nullable=False, index=True)
    created_at: Mapped[datetime] = created_at()

    submitter: Mapped[User | None] = relationship(lazy="joined")


class WebringSite(Base):
    __tablename__ = "webring_sites"
    __table_args__ = (CheckConstraint(REVIEW_CHECK, name="webring_status"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    number: Mapped[int] = mapped_column(Integer, Identity(start=1), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(String(280), nullable=False)
    url: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    owner_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    show_owner: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="pending", nullable=False, index=True)
    created_at: Mapped[datetime] = created_at()

    owner: Mapped[User | None] = relationship(lazy="joined")


class Notification(Base):
    __tablename__ = "notifications"
    # Serves the unread count shown on every logged-in page, and the per-user list.
    __table_args__ = (Index("ix_notifications_user_read", "user_id", "read_at"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    text: Mapped[str] = mapped_column(String(280), nullable=False)
    link: Mapped[str | None] = mapped_column(String(255))
    # The thread a reply signal points into: erasing or hiding the thread removes its signals by key.
    thread_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("threads.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = created_at()
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint("status in ('open','resolved','dismissed')", name="report_status"),
        CheckConstraint(
            "target_type in ('thread','reply','wall','profile','guestbook','archive','webring','daily','quote')",
            name="report_target",
        ),
        # One open report per reporter and target (discovery.report also checks it, to answer kindly).
        Index("ux_reports_open", "reporter_id", "target_id", unique=True, postgresql_where=text("status = 'open'")),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    reporter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    target_type: Mapped[str] = mapped_column(String(10), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    note: Mapped[str | None] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(10), default="open", nullable=False, index=True)
    created_at: Mapped[datetime] = created_at()
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ModerationAction(Base):
    """Append-only moderation history (also serves as the moderation audit log)."""

    __tablename__ = "moderation_actions"

    id: Mapped[uuid.UUID] = uuid_pk()
    moderator_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    target_type: Mapped[str] = mapped_column(String(10), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    reason: Mapped[str | None] = mapped_column(String(1000))
    report_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("reports.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = created_at()

    moderator: Mapped[User | None] = relationship(lazy="joined")


class Appeal(Base):
    __tablename__ = "moderation_appeals"
    __table_args__ = (
        CheckConstraint("status in ('open','upheld','overturned')", name="appeal_status"),
        Index("ux_moderation_appeals_open", "user_id", unique=True, postgresql_where=text("status = 'open'")),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    body: Mapped[str] = mapped_column(String(2000), nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="open", nullable=False)
    decision: Mapped[str | None] = mapped_column(String(1000))
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = created_at()
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(foreign_keys=[user_id], lazy="joined")


class AuditEvent(Base):
    """Non-moderation security/admin events (role changes, settings, account deletion)."""

    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = uuid_pk()
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    event: Mapped[str] = mapped_column(String(40), nullable=False)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = created_at()


class SiteSetting(Base):
    __tablename__ = "site_settings"

    key: Mapped[str] = mapped_column(String(48), primary_key=True)
    value: Mapped[dict | list | str | int | bool | None] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class Suggestion(Base):
    """Retired feature (no code uses it). The model stays one release, so a rollback to the previous version still
    finds its table; drop it with a migration once a release without the feature is live in production."""

    __tablename__ = "suggestions"
    __table_args__ = (CheckConstraint(REVIEW_CHECK, name="suggestion_status"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    submitter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    status: Mapped[str] = mapped_column(String(10), default="pending", nullable=False)
    created_at: Mapped[datetime] = created_at()
