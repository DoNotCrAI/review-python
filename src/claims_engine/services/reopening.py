"""Reopening closed or rejected claims (SPEC 3.7).

Policyholders may ask to reopen their own claim within 12 months of it being closed when they
have new evidence (an invoice, a police report). Adjusters may reopen any claim of their tenant.
A reopened claim goes back to manual review; what was already paid stays paid.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from ..core.errors import Conflict, Forbidden
from ..core.timeutils import utcnow
from ..models.claim import Claim, ClaimStatus
from . import audit
from .claim_access import is_staff, visible_claim
from .claim_service import Actor
from .state_machine import transition

REOPEN_WINDOW = timedelta(days=365)
MAX_REOPENS = 2
REOPENABLE = frozenset({ClaimStatus.CLOSED, ClaimStatus.REJECTED})


def reopen_count(claim: Claim) -> int:
    return sum(1 for flag in (claim.fraud_flags or []) if flag.startswith("reopened:"))


def reopen(session: Session, actor: Actor, claim_id: int, reason: str) -> Claim:
    claim = visible_claim(session, actor, claim_id)
    if claim.status not in REOPENABLE:
        raise Conflict(f"claim {claim.claim_number} is {claim.status.value}")
    if not is_staff(actor):
        if claim.decided_at is None or utcnow() - claim.decided_at > REOPEN_WINDOW:
            raise Forbidden("the reopening window has passed")
        if reopen_count(claim) >= MAX_REOPENS:
            raise Forbidden("claim was already reopened twice; contact your adjuster")

    previous = claim.status
    if previous is ClaimStatus.CLOSED:
        transition(claim, ClaimStatus.UNDER_REVIEW)
    else:
        claim.status = ClaimStatus.UNDER_REVIEW
    claim.approved_amount = None
    claim.decided_by = None
    claim.second_approver = None
    claim.decided_at = None
    claim.fraud_flags = [*(claim.fraud_flags or []), f"reopened:{utcnow().date().isoformat()}"]
    audit.record(
        session,
        tenant_id=actor.tenant_id,
        entity="claim",
        entity_id=claim.id,
        action="reopened",
        actor=actor.label,
        payload={"from": previous.value, "reason": reason},
    )
    session.commit()
    return claim
