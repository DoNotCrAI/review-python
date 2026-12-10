"""satisfaction surveys

Revision ID: 0026_surveys
Revises: 0025_feature_flags
Create Date: 2026-02-06 09:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0026_surveys"
down_revision = "0025_feature_flags"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "survey_invites",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("claim_id", sa.Integer, sa.ForeignKey("claims.id"), nullable=False, index=True),
        sa.Column("token", sa.String(64), nullable=False, unique=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.Column("score", sa.Integer),
        sa.Column("comment", sa.Text),
        sa.Column("answered_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("survey_invites")
