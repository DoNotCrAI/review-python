"""reserves ledger and recoveries

Revision ID: 0007_reserves_recoveries
Revises: 0006_provider_invoices
Create Date: 2025-10-21 09:44:12
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0007_reserves_recoveries"
down_revision = "0006_provider_invoices"
branch_labels = None
depends_on = None


def upgrade() -> None:
    reserve_kind = sa.Enum("indemnity", "expense", name="reserve_kind")
    recovery_kind = sa.Enum("subrogation", "salvage", "reinsurance", "overpayment", name="recovery_kind")
    recovery_status = sa.Enum("expected", "received", "written_off", name="recovery_status")
    op.create_table(
        "reserve_entries",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("claim_id", sa.Integer, sa.ForeignKey("claims.id"), nullable=False, index=True),
        sa.Column("kind", reserve_kind, nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("delta", sa.Numeric(14, 2), nullable=False),
        sa.Column("balance_after", sa.Numeric(14, 2), nullable=False),
        sa.Column("reason", sa.Text, nullable=False, server_default=""),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "recoveries",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("claim_id", sa.Integer, sa.ForeignKey("claims.id"), nullable=False, index=True),
        sa.Column("kind", recovery_kind, nullable=False),
        sa.Column("counterparty", sa.String(200), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("expected_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("received_amount", sa.Numeric(14, 2)),
        sa.Column("status", recovery_status, nullable=False, server_default="expected"),
        sa.Column("expected_by", sa.Date),
        sa.Column("received_at", sa.DateTime(timezone=True)),
        sa.Column("notes", sa.Text, nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("recoveries")
    op.drop_table("reserve_entries")
    for name in ("recovery_status", "recovery_kind", "reserve_kind"):
        sa.Enum(name=name).drop(op.get_bind(), checkfirst=True)
