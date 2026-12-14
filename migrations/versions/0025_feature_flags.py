"""feature flags

Revision ID: 0025_feature_flags
Revises: 0024_approval_authority
Create Date: 2026-02-02 10:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0025_feature_flags"
down_revision = "0024_approval_authority"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "feature_flags",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(64), nullable=False, unique=True),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("rollout_pct", sa.Integer, nullable=False, server_default="0"),
        sa.Column("description", sa.String(500), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.bulk_insert(
        sa.table("feature_flags", sa.column("name", sa.String), sa.column("enabled", sa.Boolean),
                 sa.column("rollout_pct", sa.Integer), sa.column("description", sa.String)),
        [{"name": "tenant_rules", "enabled": True, "rollout_pct": 100, "description": "Tenant adjudication rules"}],
    )


def downgrade() -> None:
    op.drop_table("feature_flags")
