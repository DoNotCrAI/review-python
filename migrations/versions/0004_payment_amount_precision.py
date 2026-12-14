"""align payment precision with provider v2; store coinsurance as a fraction

Provider v2 caps transfers at 99,999,999.99, so payments.amount is narrowed to
NUMERIC(10, 2). Coinsurance is now stored as a fraction (0.20 instead of 20.00) to match
the pricing service.

Revision ID: 0004_payment_amount_precision
Revises: 0003_multi_currency
Create Date: 2025-09-05 16:44:51
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_payment_amount_precision"
down_revision = "0003_multi_currency"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "payments",
        "amount",
        type_=sa.Numeric(10, 2),
        existing_type=sa.Numeric(14, 2),
        existing_nullable=False,
    )
    op.alter_column(
        "policies",
        "coinsurance_pct",
        type_=sa.Numeric(5, 4),
        existing_type=sa.Numeric(5, 2),
        existing_nullable=False,
    )
    op.execute("UPDATE policies SET coinsurance_pct = coinsurance_pct / 100")


def downgrade() -> None:
    op.execute("UPDATE policies SET coinsurance_pct = coinsurance_pct * 100")
    op.alter_column("policies", "coinsurance_pct", type_=sa.Numeric(5, 2), existing_type=sa.Numeric(5, 4))
    op.alter_column("payments", "amount", type_=sa.Numeric(14, 2), existing_type=sa.Numeric(10, 2))
