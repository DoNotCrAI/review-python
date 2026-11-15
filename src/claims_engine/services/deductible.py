"""Payout calculation: deductible, coinsurance and remaining annual limit."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from ..core.money import ZERO, clamp_non_negative, percent_of, quantize_money
from ..models.policy import Policy


@dataclass(frozen=True)
class PayoutBreakdown:
    approved: Decimal
    deductible_applied: Decimal
    coinsurance: Decimal
    limited_by_annual_limit: bool
    payout: Decimal


def compute_payout(policy: Policy, approved_amount: Decimal) -> PayoutBreakdown:
    """Apply the deductible once per claim, then coinsurance, then cap at the remaining limit."""
    deductible = min(policy.deductible, approved_amount)
    after_deductible = clamp_non_negative(approved_amount - deductible)
    coinsurance = percent_of(after_deductible, policy.coinsurance_pct)
    payout = quantize_money(after_deductible - coinsurance)
    limited = payout > policy.remaining_limit
    if limited:
        payout = quantize_money(max(policy.remaining_limit, ZERO))
    return PayoutBreakdown(
        approved=approved_amount,
        deductible_applied=deductible,
        coinsurance=coinsurance,
        limited_by_annual_limit=limited,
        payout=payout,
    )
