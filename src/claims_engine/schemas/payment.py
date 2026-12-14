from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from ..models.payment import PaymentStatus


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    claim_id: int
    amount: Decimal
    currency: str
    status: PaymentStatus
    provider_reference: str | None
    sent_at: datetime | None
