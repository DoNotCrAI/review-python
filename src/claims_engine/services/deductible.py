"""Payout calculation: deductible, coinsurance and remaining annual limit."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from ..core.money import ZERO, clamp_non_negative, percent_of, quantize_money
from ..models.claim import ClaimLine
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


@dataclass(frozen=True)
class LineBreakdown:
    code: str
    amount: Decimal
    deductible_applied: Decimal
    coinsurance: Decimal
    payout: Decimal


def compute_itemized_payout(
    policy: Policy, lines: Sequence[ClaimLine], remaining_limit: Decimal
) -> tuple[PayoutBreakdown, list[LineBreakdown]]:
    """Itemized payout so the statement can show deductible and coinsurance per line.

    ``remaining_limit`` must already be expressed in the claim currency.
    """
    items: list[LineBreakdown] = []
    for line in lines:
        deductible = min(policy.deductible, line.amount)
        after_deductible = clamp_non_negative(line.amount - deductible)
        coinsurance = percent_of(after_deductible, policy.coinsurance_pct)
        items.append(
            LineBreakdown(
                code=line.code,
                amount=line.amount,
                deductible_applied=deductible,
                coinsurance=coinsurance,
                payout=quantize_money(after_deductible - coinsurance),
            )
        )

    total = quantize_money(sum((i.payout for i in items), ZERO))
    limited = total > remaining_limit
    if limited:
        total = quantize_money(max(remaining_limit, ZERO))
    breakdown = PayoutBreakdown(
        approved=quantize_money(sum((i.amount for i in items), ZERO)),
        deductible_applied=quantize_money(sum((i.deductible_applied for i in items), ZERO)),
        coinsurance=quantize_money(sum((i.coinsurance for i in items), ZERO)),
        limited_by_annual_limit=limited,
        payout=total,
    )
    return breakdown, items
