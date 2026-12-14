"""catastrophe events and loss location on claims

Revision ID: 0012_catastrophes
Revises: 0011_tenant_holidays
Create Date: 2025-12-02 09:12:44
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0012_catastrophes"
down_revision = "0011_tenant_holidays"
branch_labels = None
depends_on = None


def upgrade() -> None:
    peril = sa.Enum("hurricane", "flood", "wildfire", "earthquake", "hail", name="peril")
    op.create_table(
        "catastrophe_events",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("peril", peril, nullable=False),
        sa.Column("start_date", sa.Date, nullable=False),
        sa.Column("end_date", sa.Date, nullable=False),
        sa.Column("min_lat", sa.Float, nullable=False),
        sa.Column("max_lat", sa.Float, nullable=False),
        sa.Column("min_lon", sa.Float, nullable=False),
        sa.Column("max_lon", sa.Float, nullable=False),
        sa.Column("deductible_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("fast_track_limit", sa.Numeric(14, 2), nullable=False, server_default="5000"),
        sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "code"),
    )
    op.add_column("claims", sa.Column("loss_latitude", sa.Float))
    op.add_column("claims", sa.Column("loss_longitude", sa.Float))
    op.add_column(
        "claims",
        sa.Column("catastrophe_id", sa.Integer, sa.ForeignKey("catastrophe_events.id"), nullable=True),
    )
    op.create_index("ix_claims_catastrophe_id", "claims", ["catastrophe_id"])


def downgrade() -> None:
    op.drop_index("ix_claims_catastrophe_id", table_name="claims")
    for column in ("catastrophe_id", "loss_longitude", "loss_latitude"):
        op.drop_column("claims", column)
    op.drop_table("catastrophe_events")
    sa.Enum(name="peril").drop(op.get_bind(), checkfirst=True)
