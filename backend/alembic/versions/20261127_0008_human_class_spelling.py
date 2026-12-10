"""human class spelling: "Caffeine-Optimised Human"

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-27 13:00:00

The catalog renamed this class; profiles that picked the old spelling would no longer match the directory filter.
"""
from alembic import op
import sqlalchemy as sa


revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None

OLD, NEW = 'Caffeine-Optimized Human', 'Caffeine-Optimised Human'


def _rename(old: str, new: str) -> None:
    op.execute(sa.text('update profiles set human_class = :new where human_class = :old').bindparams(old=old, new=new))


def upgrade() -> None:
    _rename(OLD, NEW)


def downgrade() -> None:
    _rename(NEW, OLD)
