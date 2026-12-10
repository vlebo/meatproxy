"""thread and channel read markers (forum-style unread tracking)

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-02
"""
import sqlalchemy as sa
from alembic import op


revision = '0011'
down_revision = '0010'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'thread_reads',
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('thread_id', sa.Uuid(), sa.ForeignKey('threads.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('read_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        'channel_reads',
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('channel_id', sa.Uuid(), sa.ForeignKey('channels.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('read_at', sa.DateTime(timezone=True), nullable=False),
    )
    # Members who exist when this runs (once, on this deploy) start with everything read, not the whole archive new.
    op.execute(
        "INSERT INTO channel_reads (user_id, channel_id, read_at)"
        " SELECT u.id, c.id, now() FROM users u CROSS JOIN channels c WHERE u.status <> 'deleted'"
    )


def downgrade() -> None:
    op.drop_table('channel_reads')
    op.drop_table('thread_reads')
