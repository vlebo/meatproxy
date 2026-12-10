"""notifications.thread_id: reply signals point at their thread by key, not only by link text

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-09

Erasing an account's threads matched notifications with LIKE per thread over the whole table (a statement timeout
for prolific authors). The key is set by new signals; this backfills the existing ones from their link.
"""
import sqlalchemy as sa
from alembic import op


revision = '0014'
down_revision = '0013'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'notifications',
        sa.Column('thread_id', sa.Uuid(), sa.ForeignKey('threads.id', ondelete='CASCADE'), nullable=True),
    )
    # Autocommit: the ALTER's table lock ends before the backfill, so the unread count is never blocked behind it.
    with op.get_context().autocommit_block():
        # Links are /meatspace/thread/<slug>[?page=N]#r-<id> (services.community.reply_urls).
        op.execute(
            "UPDATE notifications n SET thread_id = t.id FROM threads t"
            " WHERE n.link LIKE '/meatspace/thread/%' AND n.thread_id IS NULL"
            " AND t.slug = substring(n.link from '^/meatspace/thread/([^?#/]+)')"
        )
        op.execute("SET lock_timeout = 0")  # CONCURRENTLY waits for running transactions (see 0009)
        op.drop_index('ix_notifications_thread_id', table_name='notifications', postgresql_concurrently=True,
                      if_exists=True)
        op.create_index('ix_notifications_thread_id', 'notifications', ['thread_id'], postgresql_concurrently=True)
        op.execute("SET lock_timeout = '5s'")


def downgrade() -> None:
    op.drop_index('ix_notifications_thread_id', table_name='notifications')
    op.drop_column('notifications', 'thread_id')
