"""privacy requests

Revision ID: 0010_privacy_requests
Revises: 0009_claim_messages
Create Date: 2025-11-07 15:51:20
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0010_privacy_requests"
down_revision = "0009_claim_messages"
branch_labels = None
depends_on = None


def upgrade() -> None:
    kind = sa.Enum("export", "erasure", name="privacy_request_kind")
    status = sa.Enum("received", "processing", "completed", "refused", name="privacy_request_status")
    op.create_table(
        "privacy_requests",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("kind", kind, nullable=False),
        sa.Column("subject_email", sa.String(320), nullable=False, index=True),
        sa.Column("status", status, nullable=False, server_default="received"),
        sa.Column("requested_by", sa.String(64), nullable=False),
        sa.Column("result_key", sa.String(512)),
        sa.Column("refusal_reason", sa.Text),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("privacy_requests")
    sa.Enum(name="privacy_request_status").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="privacy_request_kind").drop(op.get_bind(), checkfirst=True)
