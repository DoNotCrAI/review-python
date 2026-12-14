"""weekly report schedules

Revision ID: 0027_report_schedules
Revises: 0026_surveys
Create Date: 2026-02-09 13:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0027_report_schedules"
down_revision = "0026_surveys"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "report_schedules",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("report", sa.String(32), nullable=False),
        sa.Column("recipients", sa.JSON, nullable=False),
        sa.Column("weekday", sa.Integer, nullable=False),
        sa.Column("hour", sa.Integer, nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("last_sent_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("report_schedules")
