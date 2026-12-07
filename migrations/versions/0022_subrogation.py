"""subrogation cases

Revision ID: 0022_subrogation
Revises: 0021_legal_holds
Create Date: 2026-01-19 09:20:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0022_subrogation"
down_revision = "0021_legal_holds"
branch_labels = None
depends_on = None


def upgrade() -> None:
    status = sa.Enum("open", "demanded", "settled", "abandoned", name="subrogation_status")
    op.create_table(
        "subrogation_cases",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("claim_id", sa.Integer, sa.ForeignKey("claims.id"), nullable=False, index=True),
        sa.Column("liable_party", sa.String(200), nullable=False),
        sa.Column("liable_insurer", sa.String(200), nullable=False, server_default=""),
        sa.Column("liable_reference", sa.String(64), nullable=False, server_default=""),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("demanded_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("deductible_share", sa.Numeric(14, 2), nullable=False),
        sa.Column("settled_amount", sa.Numeric(14, 2)),
        sa.Column("status", status, nullable=False, server_default="open"),
        sa.Column("limitation_date", sa.Date, nullable=False),
        sa.Column("demand_sent_at", sa.DateTime(timezone=True)),
        sa.Column("demand_letter", sa.Text),
        sa.Column("settled_at", sa.DateTime(timezone=True)),
        sa.Column("notes", sa.Text, nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("subrogation_cases")
    sa.Enum(name="subrogation_status").drop(op.get_bind(), checkfirst=True)
