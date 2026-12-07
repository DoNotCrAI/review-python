from __future__ import annotations

import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..db.base import Base, TimestampMixin


class SubrogationStatus(str, enum.Enum):
    OPEN = "open"
    DEMANDED = "demanded"
    SETTLED = "settled"
    ABANDONED = "abandoned"


class SubrogationCase(TimestampMixin, Base):
    """Recovery from the party that caused the loss (SPEC §33)."""

    __tablename__ = "subrogation_cases"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), nullable=False, index=True)
    liable_party: Mapped[str] = mapped_column(String(200), nullable=False)
    liable_insurer: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    liable_reference: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    demanded_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    deductible_share: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    settled_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    status: Mapped[SubrogationStatus] = mapped_column(
        Enum(SubrogationStatus, name="subrogation_status"), nullable=False, default=SubrogationStatus.OPEN
    )
    limitation_date: Mapped[date] = mapped_column(Date, nullable=False)
    demand_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    demand_letter: Mapped[str | None] = mapped_column(Text)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
