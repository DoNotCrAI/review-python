from __future__ import annotations

import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from ..db.base import Base, TimestampMixin


class SalvageStatus(str, enum.Enum):
    LISTED = "listed"
    SOLD = "sold"
    RETAINED = "retained"  # the policyholder keeps the damaged item


class SalvageItem(TimestampMixin, Base):
    """A total-loss item the insurer sells after paying the claim (SPEC §34)."""

    __tablename__ = "salvage_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    vin: Mapped[str | None] = mapped_column(String(17))
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    estimated_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    auction_fee_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("10.00"))
    sale_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    buyer: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[SalvageStatus] = mapped_column(
        Enum(SalvageStatus, name="salvage_status"), nullable=False, default=SalvageStatus.LISTED
    )
    sold_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
