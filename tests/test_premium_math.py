from __future__ import annotations

from datetime import date
from decimal import Decimal

from claims_engine.services.premium_math import (
    add_months,
    cancellation_refund,
    installment_schedule,
    unearned_premium,
)


def test_add_months_clamps_to_month_end() -> None:
    assert add_months(date(2025, 1, 31), 1) == date(2025, 2, 28)
    assert add_months(date(2024, 1, 31), 1) == date(2024, 2, 29)
    assert add_months(date(2025, 11, 15), 3) == date(2026, 2, 15)


def test_annual_schedule_single_installment() -> None:
    schedule = installment_schedule(Decimal("1200.00"), "annual", date(2025, 1, 1), date(2025, 12, 31))
    assert len(schedule) == 1
    assert schedule[0].amount == Decimal("1200.00")
    assert schedule[0].period_end == date(2025, 12, 31)


def test_monthly_schedule_dates() -> None:
    schedule = installment_schedule(Decimal("1200.00"), "monthly", date(2025, 1, 1), date(2025, 12, 31))
    assert len(schedule) == 12
    assert schedule[0].period_end == date(2025, 1, 31)
    assert schedule[1].period_start == date(2025, 2, 1)
    assert schedule[-1].period_end == date(2025, 12, 31)
    assert all(item.amount == Decimal("100.00") for item in schedule)


def test_unearned_premium_after_end_is_zero() -> None:
    assert unearned_premium(Decimal("1000"), date(2025, 12, 31), date(2026, 1, 5)) == 0


def test_cancel_before_start_refunds_everything() -> None:
    refund = cancellation_refund(
        Decimal("1200.00"), Decimal("300.00"), date(2025, 1, 1), date(2025, 12, 31),
        date(2024, 12, 20), by_insurer=False,
    )
    assert refund == Decimal("300.00")


def test_insurer_cancellation_mid_year_paid_in_full() -> None:
    refund = cancellation_refund(
        Decimal("3650.00"), Decimal("3650.00"), date(2025, 1, 1), date(2025, 12, 31),
        date(2025, 7, 1), by_insurer=True,
    )
    assert Decimal("1800") < refund < Decimal("1900")
