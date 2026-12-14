from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from ..models.billing import PremiumInvoiceStatus


class PremiumInvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sequence: int
    period_start: date
    period_end: date
    due_date: date
    currency: str
    amount: Decimal
    amount_paid: Decimal
    status: PremiumInvoiceStatus
    paid_at: datetime | None


class CancellationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cancel_on: date
    by_insurer: bool = False
    reason: str = Field(min_length=3, max_length=2000)


class CancellationOut(BaseModel):
    policy_id: int
    cancel_on: date
    refund: Decimal


class CollectionEvent(BaseModel):
    """Payment-provider ``collection.succeeded`` event (provider docs, Appendix A.4)."""

    id: str
    type: str
    tenant_slug: str
    policy_number: str
    amount_minor: int
    currency: str
    created: int
