from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from claims_engine.core.errors import Conflict
from claims_engine.services.endorsements import endorse, premium_adjustment

from .conftest import make_policy


def test_premium_adjustment_half_year(tenant) -> None:
    policy = make_policy(tenant, annual_premium=Decimal("1200.00"),
                         coverage_start=date(2025, 1, 1), coverage_end=date(2025, 12, 31))
    adjustment = premium_adjustment(policy, Decimal("2400.00"), date(2025, 7, 2))
    assert Decimal("590") < adjustment < Decimal("610")


def test_limit_increase_raises_remaining(session, tenant, policy) -> None:
    policy.annual_premium = Decimal("0")
    endorse(session, tenant.id, policy.id, date(2025, 6, 1), {"annual_limit": Decimal("60000.00")}, "user:1")
    assert policy.annual_limit == Decimal("60000.00")
    assert policy.remaining_limit == Decimal("60000.00")


def test_effective_date_outside_period(session, tenant, policy) -> None:
    with pytest.raises(Conflict):
        endorse(session, tenant.id, policy.id, date(2026, 6, 1), {"deductible": Decimal("100")}, "user:1")


def test_unknown_field(session, tenant, policy) -> None:
    with pytest.raises(Conflict):
        endorse(session, tenant.id, policy.id, date(2025, 6, 1), {"bank_account": Decimal("1")}, "user:1")
