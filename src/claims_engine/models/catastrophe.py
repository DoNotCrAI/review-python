from __future__ import annotations

import enum
from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, Date, Enum, Float, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..db.base import Base, TimestampMixin


class Peril(str, enum.Enum):
    HURRICANE = "hurricane"
    FLOOD = "flood"
    WILDFIRE = "wildfire"
    EARTHQUAKE = "earthquake"
    HAIL = "hail"


class CatastropheEvent(TimestampMixin, Base):
    """A declared catastrophe: claims inside its area and dates get CAT handling (SPEC §20)."""

    __tablename__ = "catastrophe_events"
    __table_args__ = (UniqueConstraint("tenant_id", "code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    peril: Mapped[Peril] = mapped_column(Enum(Peril, name="peril"), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    min_lat: Mapped[float] = mapped_column(Float, nullable=False)
    max_lat: Mapped[float] = mapped_column(Float, nullable=False)
    min_lon: Mapped[float] = mapped_column(Float, nullable=False)
    max_lon: Mapped[float] = mapped_column(Float, nullable=False)
    # CAT deductible as a percentage of the policy's annual limit (2 = 2 %).
    deductible_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    fast_track_limit: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("5000"))
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
