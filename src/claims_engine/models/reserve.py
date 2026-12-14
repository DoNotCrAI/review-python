from __future__ import annotations

import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..db.base import Base, TimestampMixin


class ReserveKind(str, enum.Enum):
    INDEMNITY = "indemnity"
    EXPENSE = "expense"


class RecoveryKind(str, enum.Enum):
    SUBROGATION = "subrogation"
    SALVAGE = "salvage"
    REINSURANCE = "reinsurance"
    OVERPAYMENT = "overpayment"


class RecoveryStatus(str, enum.Enum):
    EXPECTED = "expected"
    RECEIVED = "received"
    WRITTEN_OFF = "written_off"


class ReserveEntry(TimestampMixin, Base):
    """Append-only reserve ledger. The current reserve is the ``balance_after`` of the latest row."""

    __tablename__ = "reserve_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), nullable=False, index=True)
    kind: Mapped[ReserveKind] = mapped_column(Enum(ReserveKind, name="reserve_kind"), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    delta: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    actor: Mapped[str] = mapped_column(String(64), nullable=False)


class Recovery(TimestampMixin, Base):
    __tablename__ = "recoveries"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), nullable=False, index=True)
    kind: Mapped[RecoveryKind] = mapped_column(Enum(RecoveryKind, name="recovery_kind"), nullable=False)
    counterparty: Mapped[str] = mapped_column(String(200), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    expected_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    received_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    status: Mapped[RecoveryStatus] = mapped_column(
        Enum(RecoveryStatus, name="recovery_status"), nullable=False, default=RecoveryStatus.EXPECTED
    )
    expected_by: Mapped[date | None] = mapped_column(Date)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
