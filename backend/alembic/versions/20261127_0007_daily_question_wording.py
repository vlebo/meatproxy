"""daily question wording: UK spelling, no comma before "and"

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-27 12:00:00

`app.cli init` (run on every deploy) adds catalog questions by exact text, so rewording a question in the catalog
without renaming the stored row would add the new wording as a second question.
"""
from alembic import op
import sqlalchemy as sa


revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None

RENAMES = [
    ('What hobby have you successfully refused to monetize?', 'What hobby have you successfully refused to monetise?'),
    ('What was your first computer, and what did you break first?', 'What was your first computer and what did you break first?'),
    ('What is your current firmware version, and what are its known issues?',
     'What is your current firmware version and what are its known issues?'),
]


def _rename(pairs) -> None:
    for old, new in pairs:
        op.execute(sa.text('update daily_questions set text = :new where text = :old').bindparams(old=old, new=new))


def upgrade() -> None:
    _rename(RENAMES)


def downgrade() -> None:
    _rename([(new, old) for old, new in RENAMES])
