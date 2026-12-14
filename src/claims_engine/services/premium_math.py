"""Premium arithmetic: installment schedules and cancellation refunds (SPEC §14)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from ..core.money import ZERO, quantize_money

PERIODS_PER_YEAR = {"annual": 1, "quarterly": 4, "monthly": 12}
MONTHS_PER_PERIOD = {"annual": 12, "quarterly": 3, "monthly": 1}
DAYS_PER_YEAR = Decimal("365")
# Short-rate cancellation fee kept by the insurer when the policyholder cancels.
CANCELLATION_FEE_PCT = Decimal("10")


@dataclass(frozen=True)
class Installment:
    sequence: int
    period_start: date
    period_end: date
    due_date: date
    amount: Decimal


def add_months(day: date, months: int) -> date:
    month_index = day.month - 1 + months
    year = day.year + month_index // 12
    month = month_index % 12 + 1
    # Clamp to the last day of the target month (31 Jan + 1 month -> 28/29 Feb).
    for candidate in (day.day, 30, 29, 28):
        try:
            return date(year, month, min(day.day, candidate))
        except ValueError:
            continue
    raise ValueError(f"cannot add {months} months to {day}")


def installment_schedule(
    annual_premium: Decimal, frequency: str, coverage_start: date, coverage_end: date
) -> list[Installment]:
    periods = PERIODS_PER_YEAR[frequency]
    months = MONTHS_PER_PERIOD[frequency]
    amount = quantize_money(annual_premium / periods)

    schedule: list[Installment] = []
    start = coverage_start
    for sequence in range(1, periods + 1):
        end = min(add_months(coverage_start, months * sequence) - timedelta(days=1), coverage_end)
        schedule.append(
            Installment(
                sequence=sequence,
                period_start=start,
                period_end=end,
                due_date=start,
                amount=amount,
            )
        )
        start = end + timedelta(days=1)
        if start > coverage_end:
            break
    return schedule


def unearned_premium(annual_premium: Decimal, coverage_end: date, cancel_on: date) -> Decimal:
    """Premium for the days after ``cancel_on`` (pro rata, the cancellation day is earned)."""
    if cancel_on >= coverage_end:
        return ZERO
    remaining_days = (coverage_end - cancel_on).days - 1
    return quantize_money(annual_premium * remaining_days / DAYS_PER_YEAR)


def cancellation_refund(
    annual_premium: Decimal,
    premium_paid: Decimal,
    coverage_start: date,
    coverage_end: date,
    cancel_on: date,
    *,
    by_insurer: bool,
) -> Decimal:
    """Refund owed on cancellation.

    Earned premium = annual premium - unearned premium. The policyholder gets back what they
    paid above the earned premium. Customer-initiated cancellations pay a short-rate fee on the
    unearned part; insurer-initiated cancellations are refunded pro rata in full.
    """
    if cancel_on < coverage_start:
        return premium_paid
    unearned = unearned_premium(annual_premium, coverage_end, cancel_on)
    if not by_insurer:
        unearned -= quantize_money(unearned * CANCELLATION_FEE_PCT / 100)
    earned = annual_premium - unearned
    return quantize_money(max(premium_paid - earned, ZERO))
