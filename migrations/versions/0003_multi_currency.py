"""multi-currency claims and payments, fraud columns

Revision ID: 0003_multi_currency
Revises: 0002_audit_events
Create Date: 2025-09-04 09:02:13
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003_multi_currency"
down_revision = "0002_audit_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("claims", sa.Column("currency", sa.String(3), nullable=False))
    op.add_column("payments", sa.Column("currency", sa.String(3), nullable=False))

    op.add_column("claims", sa.Column("fraud_flags", sa.JSON, nullable=True))
    op.add_column("claims", sa.Column("fraud_model_version", sa.String(32), nullable=True))

    # Dashboards filter by status and sort by filing time.
    op.create_index("ix_claims_status_filed_at", "claims", ["status", "filed_at"])


def downgrade() -> None:
    pass
