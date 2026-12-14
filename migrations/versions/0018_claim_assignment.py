"""claim assignment to adjusters

Revision ID: 0018_claim_assignment
Revises: 0017_api_keys
Create Date: 2025-12-23 10:11:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0018_claim_assignment"
down_revision = "0017_api_keys"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("claims", sa.Column("assigned_to", sa.Integer, sa.ForeignKey("users.id")))
    op.create_index("ix_claims_assigned_to", "claims", ["assigned_to"])


def downgrade() -> None:
    op.drop_index("ix_claims_assigned_to", table_name="claims")
    op.drop_column("claims", "assigned_to")
