"""salvage items

Revision ID: 0023_salvage
Revises: 0022_subrogation
Create Date: 2026-01-21 15:02:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0023_salvage"
down_revision = "0022_subrogation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    status = sa.Enum("listed", "sold", "retained", name="salvage_status")
    op.create_table(
        "salvage_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("claim_id", sa.Integer, sa.ForeignKey("claims.id"), nullable=False, index=True),
        sa.Column("description", sa.String(500), nullable=False),
        sa.Column("vin", sa.String(17)),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("estimated_value", sa.Numeric(14, 2), nullable=False),
        sa.Column("auction_fee_pct", sa.Numeric(5, 2), nullable=False, server_default="10.00"),
        sa.Column("sale_price", sa.Numeric(14, 2)),
        sa.Column("buyer", sa.String(200)),
        sa.Column("status", status, nullable=False, server_default="listed"),
        sa.Column("sold_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("salvage_items")
