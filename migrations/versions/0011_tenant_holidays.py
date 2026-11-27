"""tenant holidays for SLA calculation

Revision ID: 0011_tenant_holidays
Revises: 0010_privacy_requests
Create Date: 2025-11-21 08:30:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0011_tenant_holidays"
down_revision = "0010_privacy_requests"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tenant_holidays",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("day", sa.Date, nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.UniqueConstraint("tenant_id", "day"),
    )
    op.create_index("ix_claim_messages_claim_author", "claim_messages", ["claim_id", "author_kind"])


def downgrade() -> None:
    op.drop_index("ix_claim_messages_claim_author", table_name="claim_messages")
    op.drop_table("tenant_holidays")
