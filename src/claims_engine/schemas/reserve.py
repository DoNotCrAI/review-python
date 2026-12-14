from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from ..models.reserve import RecoveryKind, RecoveryStatus, ReserveKind


class ReserveChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: ReserveKind
    amount: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    reason: str = Field(min_length=3, max_length=2000)


class ReserveEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: ReserveKind
    currency: str
    delta: Decimal
    balance_after: Decimal
    reason: str
    actor: str
    created_at: datetime


class ReserveSummary(BaseModel):
    claim_id: int
    currency: str
    indemnity: Decimal
    expense: Decimal
    paid: Decimal
    recovered: Decimal
    incurred: Decimal


class RecoveryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: RecoveryKind
    counterparty: str = Field(min_length=2, max_length=200)
    currency: str = Field(min_length=3, max_length=3)
    expected_amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    expected_by: date | None = None
    notes: str = Field(default="", max_length=5000)


class RecoveryReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    received_amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)


class RecoveryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    claim_id: int
    kind: RecoveryKind
    counterparty: str
    currency: str
    expected_amount: Decimal
    received_amount: Decimal | None
    status: RecoveryStatus
    expected_by: date | None
    received_at: datetime | None
