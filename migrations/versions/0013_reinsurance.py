"""reinsurance treaties and cessions

Revision ID: 0013_reinsurance
Revises: 0012_catastrophes
Create Date: 2025-12-04 15:31:09
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0013_reinsurance"
down_revision = "0012_catastrophes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    kind = sa.Enum("quota_share", "excess_of_loss", name="treaty_kind")
    op.create_table(
        "reinsurance_treaties",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("reinsurer", sa.String(200), nullable=False),
        sa.Column("kind", kind, nullable=False),
        sa.Column("cession_pct", sa.Numeric(5, 2)),
        sa.Column("retention", sa.Numeric(14, 2)),
        sa.Column("layer_limit", sa.Numeric(14, 2)),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("period_start", sa.Date, nullable=False),
        sa.Column("period_end", sa.Date, nullable=False),
        sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "reinsurance_cessions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("treaty_id", sa.Integer, sa.ForeignKey("reinsurance_treaties.id"), nullable=False, index=True),
        sa.Column("claim_id", sa.Integer, sa.ForeignKey("claims.id"), nullable=False, index=True),
        sa.Column("payment_id", sa.Integer, sa.ForeignKey("payments.id"), nullable=False, index=True),
        sa.Column("ceded_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("recovery_id", sa.Integer, sa.ForeignKey("recoveries.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("reinsurance_cessions")
    op.drop_table("reinsurance_treaties")
    sa.Enum(name="treaty_kind").drop(op.get_bind(), checkfirst=True)
