"""author and notification indexes

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-26 19:54:29.908211
"""
from alembic import op
import sqlalchemy as sa


revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


# CONCURRENTLY: build without blocking writes on a live database. That cannot run inside a transaction, hence the
# autocommit block. New notification index first, so the unread count is never without one.
# A concurrent build waits for running transactions, so env.py's 5 s lock_timeout is lifted (as in 0009). A build
# that still fails leaves an INVALID index behind: each one is dropped first, so running this again works.
def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("SET lock_timeout = 0")
        new = [('ix_notifications_user_read', 'notifications', ['user_id', 'read_at'])]
        new += [(f'ix_{t}_author_id', t, ['author_id']) for t in ('replies', 'threads', 'wall_posts')]
        for i, (name, table, cols) in enumerate(new):
            op.execute(f'DROP INDEX CONCURRENTLY IF EXISTS {name}')
            op.create_index(name, table, cols, postgresql_concurrently=True)
            if i == 0:
                op.execute('DROP INDEX CONCURRENTLY IF EXISTS ix_notifications_user_id')
        op.execute("SET lock_timeout = '5s'")  # session-wide: later migrations in this run keep env.py's guard


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("SET lock_timeout = 0")
        # IF EXISTS throughout, as in upgrade: a run that failed halfway can be run again.
        for table in ('replies', 'threads', 'wall_posts'):
            op.execute(f'DROP INDEX CONCURRENTLY IF EXISTS ix_{table}_author_id')
        op.execute('DROP INDEX CONCURRENTLY IF EXISTS ix_notifications_user_id')
        op.create_index('ix_notifications_user_id', 'notifications', ['user_id'], postgresql_concurrently=True)
        op.execute('DROP INDEX CONCURRENTLY IF EXISTS ix_notifications_user_read')
        op.execute("SET lock_timeout = '5s'")
