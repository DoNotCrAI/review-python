from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..db.base import Base, TimestampMixin


class PrivacyRequestKind(str, enum.Enum):
    EXPORT = "export"
    ERASURE = "erasure"


class PrivacyRequestStatus(str, enum.Enum):
    RECEIVED = "received"
    PROCESSING = "processing"
    COMPLETED = "completed"
    REFUSED = "refused"


class PrivacyRequest(TimestampMixin, Base):
    __tablename__ = "privacy_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    kind: Mapped[PrivacyRequestKind] = mapped_column(
        Enum(PrivacyRequestKind, name="privacy_request_kind"), nullable=False
    )
    subject_email: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    status: Mapped[PrivacyRequestStatus] = mapped_column(
        Enum(PrivacyRequestStatus, name="privacy_request_status"),
        nullable=False,
        default=PrivacyRequestStatus.RECEIVED,
    )
    requested_by: Mapped[str] = mapped_column(String(64), nullable=False)
    result_key: Mapped[str | None] = mapped_column(String(512))
    refusal_reason: Mapped[str | None] = mapped_column(Text)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
