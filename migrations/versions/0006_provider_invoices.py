"""provider invoices

Revision ID: 0006_provider_invoices
Revises: 0005_repair_network
Create Date: 2025-10-14 16:20:03
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006_provider_invoices"
down_revision = "0005_repair_network"
branch_labels = None
depends_on = None


def upgrade() -> None:
    invoice_status = sa.Enum("submitted", "approved", "rejected", "paid", name="invoice_status")
    op.create_table(
        "provider_invoices",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("provider_id", sa.Integer, sa.ForeignKey("providers.id"), nullable=False, index=True),
        sa.Column("assignment_id", sa.Integer, sa.ForeignKey("provider_assignments.id"), nullable=False),
        sa.Column("claim_id", sa.Integer, sa.ForeignKey("claims.id"), nullable=False, index=True),
        sa.Column("invoice_number", sa.String(64), nullable=False),
        sa.Column("issue_date", sa.Date, nullable=False),
        sa.Column("country", sa.String(2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("net_total", sa.Numeric(14, 2), nullable=False),
        sa.Column("tax_total", sa.Numeric(14, 2), nullable=False),
        sa.Column("gross_total", sa.Numeric(14, 2), nullable=False),
        sa.Column("status", invoice_status, nullable=False, server_default="submitted"),
        sa.Column("reviewed_by", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("rejection_reason", sa.Text),
        sa.Column("payment_id", sa.Integer, sa.ForeignKey("payments.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tenant_id", "invoice_number"),
    )
    op.create_table(
        "provider_invoice_lines",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "invoice_id",
            sa.Integer,
            sa.ForeignKey("provider_invoices.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("description", sa.String(500), nullable=False),
        sa.Column("quantity", sa.Numeric(10, 3), nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 2), nullable=False),
        sa.Column("tax_category", sa.String(16), nullable=False, server_default="standard"),
        sa.Column("net_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(14, 2), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("provider_invoice_lines")
    op.drop_table("provider_invoices")
    sa.Enum(name="invoice_status").drop(op.get_bind(), checkfirst=True)
