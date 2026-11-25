"""premium billing

Revision ID: 0008_premium_billing
Revises: 0007_reserves_recoveries
Create Date: 2025-10-28 13:12:55
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0008_premium_billing"
down_revision = "0007_reserves_recoveries"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("policies", sa.Column("annual_premium", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.add_column("policies", sa.Column("billing_frequency", sa.String(16), nullable=False, server_default="annual"))
    op.add_column("policies", sa.Column("credit_balance", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.add_column("policies", sa.Column("cancelled_on", sa.Date))

    status = sa.Enum("open", "paid", "void", name="premium_invoice_status")
    op.create_table(
        "premium_invoices",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("policy_id", sa.Integer, sa.ForeignKey("policies.id"), nullable=False, index=True),
        sa.Column("sequence", sa.Integer, nullable=False),
        sa.Column("period_start", sa.Date, nullable=False),
        sa.Column("period_end", sa.Date, nullable=False),
        sa.Column("due_date", sa.Date, nullable=False, index=True),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("amount_paid", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("status", status, nullable=False, server_default="open"),
        sa.Column("paid_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("policy_id", "sequence"),
    )
    op.create_table(
        "premium_collections",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("policy_id", sa.Integer, sa.ForeignKey("policies.id"), nullable=False, index=True),
        sa.Column("provider_event_id", sa.String(64), nullable=False, index=True),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("premium_collections")
    op.drop_table("premium_invoices")
    sa.Enum(name="premium_invoice_status").drop(op.get_bind(), checkfirst=True)
    for column in ("cancelled_on", "credit_balance", "billing_frequency", "annual_premium"):
        op.drop_column("policies", column)
