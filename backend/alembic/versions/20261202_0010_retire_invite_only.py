"""retire the invite_only and contact_email settings

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-02
"""
from alembic import op


revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None


# Invite-only closed registration; the setting is gone, so a site that had it on must stay closed.
def upgrade() -> None:
    op.execute(
        """
        INSERT INTO site_settings (key, value, updated_at)
        SELECT 'registration_enabled', 'false'::json, now()
        FROM site_settings WHERE key = 'invite_only' AND value::text = 'true'
        ON CONFLICT (key) DO UPDATE SET value = 'false'::json, updated_at = now()
        """
    )
    op.execute("DELETE FROM site_settings WHERE key IN ('invite_only', 'contact_email')")


def downgrade() -> None:
    pass  # older code defaults both settings; registration stays as the upgrade left it
