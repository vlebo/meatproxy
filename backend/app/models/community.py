import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models._base import VISIBILITY_CHECK, VISIBLE, created_at, utcnow, uuid_pk
from app.models.identity import User


class Channel(Base):
    __tablename__ = "channels"

    id: Mapped[uuid.UUID] = uuid_pk()
    slug: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    description: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Thread(Base):
    __tablename__ = "threads"
    __table_args__ = (
        CheckConstraint(VISIBILITY_CHECK, name="thread_visibility"),
        Index("ix_threads_channel_activity", "channel_id", "last_activity_at"),
        Index("ix_threads_search", "search", postgresql_using="gin"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    number: Mapped[int] = mapped_column(Integer, Identity(start=1), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    channel_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("channels.id"), nullable=False)
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    body_md: Mapped[str] = mapped_column(Text, nullable=False)
    body_html: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = created_at()
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    moved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # last change of channel
    reply_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    visibility: Mapped[str] = mapped_column(String(8), default=VISIBLE, nullable=False)
    search = mapped_column(
        TSVECTOR, Computed("to_tsvector('english', coalesce(title,'') || ' ' || coalesce(body_md,''))", persisted=True)
    )

    channel: Mapped[Channel] = relationship(lazy="joined")
    author: Mapped[User | None] = relationship(lazy="joined")


class Reply(Base):
    __tablename__ = "replies"
    __table_args__ = (
        CheckConstraint(VISIBILITY_CHECK, name="reply_visibility"),
        Index("ix_replies_thread_created_id", "thread_id", "created_at", "id"),  # = the page order
        Index("ix_replies_search", "search", postgresql_using="gin"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    thread_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("threads.id", ondelete="CASCADE"), nullable=False)
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    quote_reply_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("replies.id", ondelete="SET NULL"), index=True)
    body_md: Mapped[str] = mapped_column(Text, nullable=False)
    body_html: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = created_at()
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    visibility: Mapped[str] = mapped_column(String(8), default=VISIBLE, nullable=False)
    search = mapped_column(TSVECTOR, Computed("to_tsvector('english', coalesce(body_md,''))", persisted=True))

    author: Mapped[User | None] = relationship(lazy="joined")
    thread: Mapped[Thread] = relationship()


class ThreadSubscription(Base):
    __tablename__ = "thread_subscriptions"
    __table_args__ = (UniqueConstraint("user_id", "thread_id"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    thread_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("threads.id", ondelete="CASCADE"), index=True)


class ThreadRead(Base):
    """How far a member has read a thread: replies created after read_at are unread for them."""

    __tablename__ = "thread_reads"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    thread_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("threads.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ChannelRead(Base):
    """ "Mark channel as read": everything in the channel up to read_at counts as read."""

    __tablename__ = "channel_reads"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    channel_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("channels.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Bookmark(Base):
    __tablename__ = "bookmarks"
    __table_args__ = (UniqueConstraint("user_id", "thread_id"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    thread_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("threads.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = created_at()


class WallPost(Base):
    """A Wall transmission. Replies are WallPosts with parent_id set."""

    __tablename__ = "wall_posts"
    __table_args__ = (
        CheckConstraint(VISIBILITY_CHECK, name="wall_visibility"),
        CheckConstraint("char_length(body) <= 500", name="wall_len"),
        Index("ix_wall_search", "search", postgresql_using="gin"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    number: Mapped[int] = mapped_column(Integer, Identity(start=1), unique=True, nullable=False)
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("wall_posts.id", ondelete="CASCADE"), index=True)
    body: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    visibility: Mapped[str] = mapped_column(String(8), default=VISIBLE, nullable=False)
    search = mapped_column(TSVECTOR, Computed("to_tsvector('english', coalesce(body,''))", persisted=True))

    author: Mapped[User | None] = relationship(lazy="joined")


class Reaction(Base):
    __tablename__ = "reactions"
    __table_args__ = (
        UniqueConstraint("user_id", "target_type", "target_id", "kind"),
        Index("ix_reactions_target", "target_type", "target_id"),
        CheckConstraint("target_type in ('thread','reply','wall','quote')", name="reaction_target"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    target_type: Mapped[str] = mapped_column(String(8), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    created_at: Mapped[datetime] = created_at()
