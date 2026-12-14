"""Automatic adjudication rules.

Order matters (see SPEC §3):
1. Coverage failures reject the claim.
2. A fraud score at or above the review threshold sends it to manual review.
3. Amounts above the second-approval threshold need two approvers.
4. Amounts at or below the auto-approve limit are approved automatically.
5. Everything else goes to manual review.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from ..core.config import Settings
from ..core.errors import CoverageError
from ..models.claim import Claim, ClaimStatus
from ..models.policy import Policy
from .coverage import check_coverage


@dataclass(frozen=True)
class Decision:
    outcome: ClaimStatus
    approved_amount: Decimal | None
    reasons: tuple[str, ...]


def adjudicate(claim: Claim, policy: Policy, settings: Settings) -> Decision:
    try:
        check_coverage(policy, claim)
    except CoverageError as exc:
        return Decision(ClaimStatus.REJECTED, None, (f"coverage: {exc.message}",))

    if (
        claim.fraud_score is not None
        and claim.fraud_score > settings.fraud_review_threshold
    ):
        return Decision(ClaimStatus.UNDER_REVIEW, None, ("fraud_score_review",))

    # Thresholds are compared against the claimed amount in the claim's own currency so that
    # adjusters see the same number the customer submitted.
    amount = claim.claimed_amount
    if amount > settings.second_approval_threshold:
        return Decision(ClaimStatus.PENDING_SECOND_APPROVAL, amount, ("above_second_approval",))

    if amount <= settings.auto_approve_limit:
        return Decision(ClaimStatus.APPROVED, amount, ("auto_approved",))

    return Decision(ClaimStatus.UNDER_REVIEW, None, ("manual_review",))
