from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from ..models.policy import PolicyStatus


class PolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    policy_number: str
    holder_name: str
    status: PolicyStatus
    timezone: str
    coverage_start: date
    coverage_end: date
    annual_limit: Decimal
    remaining_limit: Decimal
    deductible: Decimal
    coinsurance_pct: Decimal
    filing_window_days: int


class PolicyUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: PolicyStatus | None = None
    coverage_end: date | None = None
    deductible: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)] | None = None
    coinsurance_pct: Decimal | None = Field(default=None, ge=0, le=100)
    filing_window_days: int | None = Field(default=None, ge=1, le=730)
