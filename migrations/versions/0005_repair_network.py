"""repair network: providers and assignments

Revision ID: 0005_repair_network
Revises: 0004_payment_amount_precision
Create Date: 2025-10-08 11:02:40
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005_repair_network"
down_revision = "0004_payment_amount_precision"
branch_labels = None
depends_on = None


def upgrade() -> None:
    provider_kind = sa.Enum("repair_shop", "clinic", "towing", "loss_adjuster", name="provider_kind")
    assignment_status = sa.Enum("offered", "accepted", "declined", "completed", name="assignment_status")
    op.create_table(
        "providers",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("kind", provider_kind, nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("phone", sa.String(32), nullable=False, server_default=""),
        sa.Column("address", sa.String(500), nullable=False, server_default=""),
        sa.Column("latitude", sa.Float, nullable=False),
        sa.Column("longitude", sa.Float, nullable=False),
        sa.Column("rating", sa.Numeric(3, 2), nullable=False, server_default="0"),
        sa.Column("bank_account", sa.String(64), nullable=False, server_default=""),
        sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("api_key_prefix", sa.String(8), unique=True),
        sa.Column("api_key_hash", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_providers_geo", "providers", ["tenant_id", "latitude", "longitude"])
    op.create_table(
        "provider_assignments",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("claim_id", sa.Integer, sa.ForeignKey("claims.id"), nullable=False, index=True),
        sa.Column("provider_id", sa.Integer, sa.ForeignKey("providers.id"), nullable=False, index=True),
        sa.Column("status", assignment_status, nullable=False, server_default="offered"),
        sa.Column("offered_by", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("responded_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("claim_id", "provider_id"),
    )


def downgrade() -> None:
    op.drop_table("provider_assignments")
    op.drop_index("ix_providers_geo", table_name="providers")
    op.drop_table("providers")
    sa.Enum(name="assignment_status").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="provider_kind").drop(op.get_bind(), checkfirst=True)
