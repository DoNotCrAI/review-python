"""claim messages

Revision ID: 0009_claim_messages
Revises: 0008_premium_billing
Create Date: 2025-11-03 10:08:31
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0009_claim_messages"
down_revision = "0008_premium_billing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    author_kind = sa.Enum("staff", "policyholder", "provider", "system", name="author_kind")
    op.create_table(
        "claim_messages",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("claim_id", sa.Integer, sa.ForeignKey("claims.id"), nullable=False, index=True),
        sa.Column("author_kind", author_kind, nullable=False),
        sa.Column("author_ref", sa.String(64), nullable=False),
        sa.Column("author_name", sa.String(200), nullable=False),
        sa.Column("body", sa.Text, nullable=False),
        sa.Column("internal", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("read_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("claim_messages")
    sa.Enum(name="author_kind").drop(op.get_bind(), checkfirst=True)
