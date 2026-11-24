from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..core.currency import validate_currency
from ..models.invoice import InvoiceStatus


class InvoiceLineIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=1, max_length=500)
    quantity: Decimal = Field(gt=0, max_digits=10, decimal_places=3)
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    tax_category: str = Field(default="standard", pattern="^(standard|reduced|zero|exempt)$")


class InvoiceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assignment_id: int
    invoice_number: str = Field(min_length=1, max_length=64)
    issue_date: date
    country: str = Field(min_length=2, max_length=2)
    currency: str = Field(min_length=3, max_length=3)
    lines: list[InvoiceLineIn] = Field(min_length=1, max_length=100)

    @field_validator("currency")
    @classmethod
    def supported_currency(cls, value: str) -> str:
        return validate_currency(value)

    @field_validator("country")
    @classmethod
    def upper_country(cls, value: str) -> str:
        return value.upper()


class InvoiceLineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    description: str
    quantity: Decimal
    unit_price: Decimal
    tax_category: str
    net_amount: Decimal
    tax_amount: Decimal


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    provider_id: int
    claim_id: int
    invoice_number: str
    issue_date: date
    country: str
    currency: str
    net_total: Decimal
    tax_total: Decimal
    gross_total: Decimal
    status: InvoiceStatus
    reviewed_at: datetime | None
    rejection_reason: str | None
    lines: list[InvoiceLineOut]


class InvoiceReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approve: bool
    reason: str | None = Field(default=None, max_length=2000)
