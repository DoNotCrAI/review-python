"""approval authority matrix

Revision ID: 0024_approval_authority
Revises: 0023_salvage
Create Date: 2026-01-26 11:15:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0024_approval_authority"
down_revision = "0023_salvage"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "approval_authorities",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("role", sa.String(64), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("max_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "role", name="uq_authority_tenant_role"),
    )


def downgrade() -> None:
    op.drop_table("approval_authorities")
