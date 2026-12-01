"""tenant setting overrides

Revision ID: 0015_tenant_settings
Revises: 0014_outbound_webhooks
Create Date: 2025-12-10 10:02:13
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0015_tenant_settings"
down_revision = "0014_outbound_webhooks"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tenant_settings",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("value", sa.String(2048), nullable=False),
        sa.Column("updated_by", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "key"),
    )


def downgrade() -> None:
    op.drop_table("tenant_settings")
