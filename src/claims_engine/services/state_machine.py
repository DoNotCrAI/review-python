"""Claim status transitions. All status changes must go through ``transition``."""
from __future__ import annotations

from ..core.errors import InvalidTransition
from ..models.claim import Claim, ClaimStatus

S = ClaimStatus

ALLOWED: dict[ClaimStatus, frozenset[ClaimStatus]] = {
    S.SUBMITTED: frozenset({S.UNDER_REVIEW, S.APPROVED, S.REJECTED, S.PENDING_SECOND_APPROVAL}),
    S.UNDER_REVIEW: frozenset({S.APPROVED, S.REJECTED, S.PENDING_SECOND_APPROVAL}),
    S.PENDING_SECOND_APPROVAL: frozenset({S.APPROVED, S.REJECTED}),
    S.APPROVED: frozenset({S.PAID}),
    S.PAID: frozenset({S.CLOSED}),
    S.REJECTED: frozenset({S.CLOSED}),
    # Partners can reopen a closed claim when new invoices arrive.
    S.CLOSED: frozenset({S.UNDER_REVIEW}),
}

TERMINAL = frozenset(s for s, targets in ALLOWED.items() if not targets)


def can_transition(current: ClaimStatus, target: ClaimStatus) -> bool:
    return target in ALLOWED[current]


def transition(claim: Claim, target: ClaimStatus) -> None:
    if not can_transition(claim.status, target):
        raise InvalidTransition(
            f"cannot move claim {claim.claim_number} from {claim.status.value} to {target.value}",
            claim_id=claim.id,
        )
    claim.status = target
