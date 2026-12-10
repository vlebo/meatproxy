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
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models._base import created_at, uuid_pk


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role in ('member','moderator','admin')", name="role_valid"),
        CheckConstraint("status in ('active','suspended','deleted')", name="status_valid"),
        CheckConstraint("username_lower = lower(username)", name="username_lower_valid"),
        CheckConstraint("email_lower = lower(email)", name="email_lower_valid"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    # Public sequential Meat ID number, rendered meat_000042.
    meat_number: Mapped[int] = mapped_column(Integer, Identity(start=1), unique=True, nullable=False)
    username: Mapped[str] = mapped_column(String(24), nullable=False)
    username_lower: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(254))
    email_lower: Mapped[str | None] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16), default="member", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    posting_restricted_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suspended_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    profile: Mapped["Profile"] = relationship(back_populates="user", uselist=False, lazy="joined")

    @property
    def meat_id(self) -> str:
        return f"meat_{self.meat_number:06d}"

    @property
    def is_verified(self) -> bool:
        return self.email_verified_at is not None

    @property
    def is_staff(self) -> bool:
        return self.role in ("moderator", "admin")


class Profile(Base):
    __tablename__ = "profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    display_name: Mapped[str | None] = mapped_column(String(48))
    bio: Mapped[str | None] = mapped_column(String(280))
    about: Mapped[str | None] = mapped_column(Text)
    human_class: Mapped[str | None] = mapped_column(String(48))
    firmware: Mapped[str | None] = mapped_column(String(48))
    motivation: Mapped[str | None] = mapped_column(String(64))
    vulnerabilities: Mapped[str | None] = mapped_column(String(120))
    abilities: Mapped[str | None] = mapped_column(String(120))
    favourite_excuse: Mapped[str | None] = mapped_column(String(160))
    favourite_tech: Mapped[str | None] = mapped_column(String(64))
    current_status: Mapped[str | None] = mapped_column(String(80))
    signature: Mapped[str | None] = mapped_column(String(160))
    website: Mapped[str | None] = mapped_column(String(255))
    region: Mapped[str | None] = mapped_column(String(48))
    interests: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    links: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    avatar: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    self_badges: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    # Privacy controls
    in_directory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    show_activity: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    show_presence: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # New accounts start out of search engines; /welcome asks, and Settings → Privacy changes it.
    indexable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    guestbook_mode: Mapped[str] = mapped_column(String(8), default="members", nullable=False)  # off|members
    # Preferences
    theme: Mapped[str] = mapped_column(String(8), default="system", nullable=False)
    signal_prefs: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    page: Mapped[dict] = mapped_column(
        JSON, default=dict, server_default="{}", nullable=False
    )  # MeatPage presets; {} means defaults
    onboarded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped[User] = relationship(back_populates="profile")


class FavouriteHuman(Base):
    """One-way "favourite humans" list on a MeatPage. No counts are shown anywhere and nobody is notified."""

    __tablename__ = "favourite_humans"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    target_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    created_at: Mapped[datetime] = created_at()


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = created_at()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user_agent: Mapped[str | None] = mapped_column(String(160))


class AuthToken(Base):
    """Email verification, password reset and email-change tokens (hashed, single use)."""

    __tablename__ = "auth_tokens"
    __table_args__ = (CheckConstraint("purpose in ('verify','reset','email')", name="purpose_valid"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(8), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = created_at()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    new_email: Mapped[str | None] = mapped_column(String(254))  # purpose='email': the address being confirmed


class UserBadge(Base):
    __tablename__ = "user_badges"
    __table_args__ = (UniqueConstraint("user_id", "badge_key"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    badge_key: Mapped[str] = mapped_column(String(32), nullable=False)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    awarded_at: Mapped[datetime] = created_at()


class ManifestoSignature(Base):
    __tablename__ = "manifesto_signatures"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = created_at()


class DailyCheckin(Base):
    __tablename__ = "daily_checkins"
    __table_args__ = (UniqueConstraint("user_id", "day"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    day: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = created_at()
