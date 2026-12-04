"""tenant adjudication rules

Revision ID: 0019_adjudication_rules
Revises: 0018_claim_assignment
Create Date: 2026-01-05 10:40:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0019_adjudication_rules"
down_revision = "0018_claim_assignment"
branch_labels = None
depends_on = None


def upgrade() -> None:
    action = sa.Enum("review", "flag", "reject", name="rule_action")
    op.create_table(
        "adjudication_rules",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("expression", sa.Text, nullable=False),
        sa.Column("action", action, nullable=False),
        sa.Column("priority", sa.String(8), nullable=False, server_default="100"),
        sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("adjudication_rules")
    sa.Enum(name="rule_action").drop(op.get_bind(), checkfirst=True)
