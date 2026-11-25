from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..db.base import Base, TimestampMixin


class AuthorKind(str, enum.Enum):
    STAFF = "staff"
    POLICYHOLDER = "policyholder"
    PROVIDER = "provider"
    SYSTEM = "system"


class ClaimMessage(TimestampMixin, Base):
    __tablename__ = "claim_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), nullable=False, index=True)
    author_kind: Mapped[AuthorKind] = mapped_column(Enum(AuthorKind, name="author_kind"), nullable=False)
    author_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    author_name: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    # Internal notes are visible to insurer staff only (SPEC 15.2).
    internal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
