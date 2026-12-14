from __future__ import annotations

import enum

from sqlalchemy import Boolean, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..db.base import Base, TimestampMixin


class RuleAction(str, enum.Enum):
    REVIEW = "review"
    FLAG = "flag"
    REJECT = "reject"


class AdjudicationRule(TimestampMixin, Base):
    """Tenant-defined adjudication rule (SPEC §31)."""

    __tablename__ = "adjudication_rules"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    expression: Mapped[str] = mapped_column(Text, nullable=False)
    action: Mapped[RuleAction] = mapped_column(Enum(RuleAction, name="rule_action"), nullable=False)
    # Lower runs first.
    priority: Mapped[str] = mapped_column(String(8), nullable=False, default="100")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
