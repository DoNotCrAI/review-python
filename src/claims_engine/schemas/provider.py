from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from ..models.claim import ClaimStatus
from ..models.provider import AssignmentStatus, ProviderKind


class ProviderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=200)
    kind: ProviderKind
    email: EmailStr
    phone: str = Field(default="", max_length=32)
    address: str = Field(default="", max_length=500)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    bank_account: str = Field(default="", max_length=64)


class ProviderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    kind: ProviderKind
    phone: str
    address: str
    rating: Decimal
    distance_km: float | None = None


class ProviderCreated(ProviderOut):
    api_key: str


class AssignmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_id: int


class AssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    claim_id: int
    provider_id: int
    status: AssignmentStatus
    responded_at: datetime | None


class ProviderClaimView(BaseModel):
    """What a provider sees about a claim it was assigned to."""

    model_config = ConfigDict(from_attributes=True)

    assignment_id: int
    assignment_status: AssignmentStatus
    claim_number: str
    claim_status: ClaimStatus
    incident_date: date
    description: str
    holder_name: str
    holder_email: str
    holder_phone: str | None = None
    bank_account: str
    policy_number: str
