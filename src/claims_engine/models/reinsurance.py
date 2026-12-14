from __future__ import annotations

import enum
from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from ..db.base import Base, TimestampMixin


class TreatyKind(str, enum.Enum):
    QUOTA_SHARE = "quota_share"
    EXCESS_OF_LOSS = "excess_of_loss"


class Treaty(TimestampMixin, Base):
    __tablename__ = "reinsurance_treaties"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    reinsurer: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[TreatyKind] = mapped_column(Enum(TreatyKind, name="treaty_kind"), nullable=False)
    # Quota share: share ceded, in percent (30 = 30 %).
    cession_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    # Excess of loss: per-claim retention and layer limit, in the treaty currency.
    retention: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    layer_limit: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Cession(TimestampMixin, Base):
    __tablename__ = "reinsurance_cessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    treaty_id: Mapped[int] = mapped_column(ForeignKey("reinsurance_treaties.id"), nullable=False, index=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), nullable=False, index=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payments.id"), nullable=False, index=True)
    ceded_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    recovery_id: Mapped[int | None] = mapped_column(ForeignKey("recoveries.id"))
