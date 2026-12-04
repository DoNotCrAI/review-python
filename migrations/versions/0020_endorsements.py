"""policy endorsements

Revision ID: 0020_endorsements
Revises: 0019_adjudication_rules
Create Date: 2026-01-07 13:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0020_endorsements"
down_revision = "0019_adjudication_rules"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "endorsements",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("policy_id", sa.Integer, sa.ForeignKey("policies.id"), nullable=False, index=True),
        sa.Column("effective_date", sa.Date, nullable=False),
        sa.Column("changes", sa.JSON, nullable=False),
        sa.Column("previous", sa.JSON, nullable=False),
        sa.Column("premium_adjustment", sa.Numeric(14, 2), nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("endorsements")
