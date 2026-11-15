from __future__ import annotations

from decimal import Decimal

from claims_engine.services.deductible import compute_payout

from .conftest import make_policy


def test_deductible_then_coinsurance(tenant) -> None:
    policy = make_policy(tenant, deductible=Decimal("250.00"), coinsurance_pct=Decimal("20.00"))
    result = compute_payout(policy, Decimal("1250.00"))
    # 1250 - 250 = 1000; policyholder pays 20 % = 200; payout 800
    assert result.deductible_applied == Decimal("250.00")
    assert result.coinsurance == Decimal("200.00")
    assert result.payout == Decimal("800.00")
    assert result.limited_by_annual_limit is False


def test_deductible_larger_than_claim(tenant) -> None:
    policy = make_policy(tenant, deductible=Decimal("500.00"))
    result = compute_payout(policy, Decimal("300.00"))
    assert result.payout == Decimal("0.00")


def test_capped_by_remaining_limit(tenant) -> None:
    policy = make_policy(tenant, remaining_limit=Decimal("100.00"), coinsurance_pct=Decimal("0"))
    result = compute_payout(policy, Decimal("1000.00"))
    assert result.payout == Decimal("100.00")
    assert result.limited_by_annual_limit is True


def test_rounding_half_up(tenant) -> None:
    policy = make_policy(tenant, deductible=Decimal("0"), coinsurance_pct=Decimal("12.50"))
    # 0.125 * 10.10 = 1.2625 -> 1.26 coinsurance; payout 8.84
    result = compute_payout(policy, Decimal("10.10"))
    assert result.coinsurance == Decimal("1.26")
    assert result.payout == Decimal("8.84")
