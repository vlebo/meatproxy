"""indexes on foreign-key columns; reply page order index; drop two redundant indexes

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-09

Deleting a user (prune of never-verified accounts) or a report checks every referencing column: without an index,
that is a sequential scan of the table per deleted row.
"""
from alembic import op


revision = '0013'
down_revision = '0012'
branch_labels = None
depends_on = None

FK_COLUMNS = [
    ('archive_entries', 'submitter_id'),
    ('audit_events', 'actor_id'),
    ('bookmarks', 'thread_id'),
    ('channel_reads', 'channel_id'),
    ('daily_responses', 'question_id'),
    ('guestbook_entries', 'author_id'),
    ('moderation_actions', 'moderator_id'),
    ('moderation_actions', 'report_id'),
    ('moderation_appeals', 'decided_by'),
    ('quotes', 'submitter_id'),
    ('replies', 'quote_reply_id'),
    ('reports', 'reporter_id'),
    ('reports', 'resolved_by'),
    ('suggestions', 'submitter_id'),
    ('thread_reads', 'thread_id'),
    ('webring_sites', 'owner_id'),
]
# The leading column of UNIQUE (user_id, ...) already serves these.
REDUNDANT = [('bookmarks', 'user_id'), ('user_badges', 'user_id')]


def _create(name: str, table: str, cols: list[str]) -> None:
    # Re-runnable: a failed CONCURRENTLY build leaves an INVALID index behind under the same name.
    op.drop_index(name, table_name=table, postgresql_concurrently=True, if_exists=True)
    op.create_index(name, table, cols, postgresql_concurrently=True)


# CONCURRENTLY as in 0005/0009: no write lock on a live database; it waits for running transactions by design.
def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("SET lock_timeout = 0")
        for table, col in FK_COLUMNS:
            _create(f'ix_{table}_{col}', table, [col])
        # Reply pages order by (created_at, id): with id in the index, page N is an index scan without a sort.
        _create('ix_replies_thread_created_id', 'replies', ['thread_id', 'created_at', 'id'])
        op.drop_index('ix_replies_thread_created', table_name='replies', postgresql_concurrently=True, if_exists=True)
        for table, col in REDUNDANT:
            op.drop_index(f'ix_{table}_{col}', table_name=table, postgresql_concurrently=True, if_exists=True)
        op.execute("SET lock_timeout = '5s'")  # session-wide: later migrations in this run keep env.py's guard


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("SET lock_timeout = 0")
        for table, col in REDUNDANT:
            _create(f'ix_{table}_{col}', table, [col])
        _create('ix_replies_thread_created', 'replies', ['thread_id', 'created_at'])
        op.drop_index('ix_replies_thread_created_id', table_name='replies', postgresql_concurrently=True)
        for table, col in FK_COLUMNS:
            op.drop_index(f'ix_{table}_{col}', table_name=table, postgresql_concurrently=True)
        op.execute("SET lock_timeout = '5s'")
