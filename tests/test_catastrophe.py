from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

from claims_engine.models.catastrophe import CatastropheEvent, Peril
from claims_engine.services.catastrophe import cat_deductible, in_event

# Box around Tampa Bay: latitude 27-28.5, longitude -83.2..-82.0 (square, see SPEC 20.2 examples).
EVENT = CatastropheEvent(
    code="HU-2025-MILTON",
    name="Hurricane Milton",
    peril=Peril.HURRICANE,
    start_date=date(2025, 10, 9),
    end_date=date(2025, 10, 12),
    min_lat=-83.0,
    max_lat=28.0,
    min_lon=-83.0,
    max_lon=28.0,
    deductible_pct=Decimal("2"),
)


def _claim(lat: float | None, lon: float | None, day: date) -> MagicMock:
    claim = MagicMock()
    claim.loss_latitude = lat
    claim.loss_longitude = lon
    claim.incident_date = day
    return claim


def test_claim_inside_event() -> None:
    assert in_event(EVENT, _claim(27.9, -82.5, date(2025, 10, 10)))


def test_claim_without_location() -> None:
    assert not in_event(EVENT, _claim(None, None, date(2025, 10, 10)))


def test_claim_before_event() -> None:
    assert not in_event(EVENT, _claim(27.9, -82.5, date(2025, 10, 1)))


def test_cat_deductible_higher_than_regular() -> None:
    policy = MagicMock(deductible=Decimal("250.00"), annual_limit=Decimal("100000.00"))
    assert cat_deductible(policy, EVENT) == Decimal("2000.00")


def test_regular_deductible_kept_when_higher() -> None:
    policy = MagicMock(deductible=Decimal("5000.00"), annual_limit=Decimal("100000.00"))
    assert cat_deductible(policy, EVENT) == Decimal("5000.00")
