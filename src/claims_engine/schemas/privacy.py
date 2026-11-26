from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from ..models.privacy import PrivacyRequestKind, PrivacyRequestStatus


class PrivacyRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: PrivacyRequestKind
    subject_email: str = Field(min_length=3, max_length=320)


class PrivacyRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: PrivacyRequestKind
    subject_email: str
    status: PrivacyRequestStatus
    refusal_reason: str | None
    completed_at: datetime | None
    download_url: str | None = None
