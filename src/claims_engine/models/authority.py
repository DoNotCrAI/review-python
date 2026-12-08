from __future__ import annotations

from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..db.base import Base, TimestampMixin


class ApprovalAuthority(TimestampMixin, Base):
    """Largest amount a role may approve on its own, per tenant (SPEC 3.8)."""

    __tablename__ = "approval_authorities"
    __table_args__ = (UniqueConstraint("tenant_id", "role", name="uq_authority_tenant_role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(64), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    max_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
