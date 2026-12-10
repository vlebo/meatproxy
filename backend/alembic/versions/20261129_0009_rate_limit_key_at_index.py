"""rate-limit (key, at) index

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-29
"""
from alembic import op


revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


# The per-key window count filters on key and at. CONCURRENTLY (see 0005) waits for running transactions by design,
# so env.py's lock_timeout is lifted for it.
def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("SET lock_timeout = 0")
        op.create_index('ix_rate_limit_hits_key_at', 'rate_limit_hits', ['key', 'at'], postgresql_concurrently=True)
        op.drop_index('ix_rate_limit_hits_key', table_name='rate_limit_hits', postgresql_concurrently=True)
        op.execute("SET lock_timeout = '5s'")  # session-wide: later migrations in this run keep env.py's guard


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("SET lock_timeout = 0")
        op.create_index('ix_rate_limit_hits_key', 'rate_limit_hits', ['key'], postgresql_concurrently=True)
        op.drop_index('ix_rate_limit_hits_key_at', table_name='rate_limit_hits', postgresql_concurrently=True)
        op.execute("SET lock_timeout = '5s'")
