"""meatpages: page presets and favourite humans

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-26 21:30:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('profiles', sa.Column('page', sa.JSON(), server_default='{}', nullable=False))
    op.create_table(
        'favourite_humans',
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('target_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_favourite_humans_target_id', 'favourite_humans', ['target_id'])


def downgrade() -> None:
    op.drop_table('favourite_humans')
    op.drop_column('profiles', 'page')
