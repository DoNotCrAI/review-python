from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..core.currency import validate_currency
from ..models.claim import ClaimStatus


class ClaimLineIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=32)
    description: str = Field(default="", max_length=500)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class ClaimCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_number: str = Field(min_length=1, max_length=32)
    incident_date: date
    currency: str = Field(default="USD", min_length=3, max_length=3)
    description: str = Field(default="", max_length=5000)
    lines: list[ClaimLineIn] = Field(min_length=1, max_length=200)
    loss_latitude: float | None = Field(default=None, ge=-90, le=90)
    loss_longitude: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("currency")
    @classmethod
    def supported_currency(cls, value: str) -> str:
        return validate_currency(value)

    @field_validator("incident_date")
    @classmethod
    def not_in_future(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("incident_date cannot be in the future")
        return value


class ClaimLineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    description: str
    amount: Decimal


class ClaimOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    claim_number: str
    status: ClaimStatus
    policy_number: str
    holder_name: str
    incident_date: date
    filed_at: datetime
    currency: str
    claimed_amount: Decimal
    approved_amount: Decimal | None
    payout_amount: Decimal | None
    payments_total: Decimal
    lines: list[ClaimLineOut] = []


class ClaimDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approve: bool
    approved_amount: Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)] | None = None
    reason: str = Field(min_length=3, max_length=2000)
