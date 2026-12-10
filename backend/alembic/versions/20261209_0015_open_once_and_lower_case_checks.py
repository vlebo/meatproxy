"""one open report per reporter and target, one open appeal per member; lower-case key checks

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-09

The API already keeps these rules (advisory lock and re-check); now the schema does too, for any other writer.
If an index build fails on existing duplicates, close the extra open rows and re-run: the step is re-runnable.
"""
from alembic import op


revision = '0015'
down_revision = '0014'
branch_labels = None
depends_on = None

OPEN_ONCE = [
    ('ux_reports_open', 'reports', ['reporter_id', 'target_id']),
    ('ux_moderation_appeals_open', 'moderation_appeals', ['user_id']),
]


def upgrade() -> None:
    op.create_check_constraint('username_lower_valid', 'users', 'username_lower = lower(username)')
    op.create_check_constraint('email_lower_valid', 'users', 'email_lower = lower(email)')
    with op.get_context().autocommit_block():
        op.execute("SET lock_timeout = 0")  # CONCURRENTLY waits for running transactions (see 0009)
        for name, table, cols in OPEN_ONCE:
            op.drop_index(name, table_name=table, postgresql_concurrently=True, if_exists=True)
            op.create_index(
                name, table, cols, unique=True, postgresql_where="status = 'open'", postgresql_concurrently=True
            )
        op.execute("SET lock_timeout = '5s'")


def downgrade() -> None:
    for name, table, _cols in OPEN_ONCE:
        op.drop_index(name, table_name=table)
    op.drop_constraint('email_lower_valid', 'users', type_='check')
    op.drop_constraint('username_lower_valid', 'users', type_='check')
