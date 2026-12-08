"""Claim intake and manual decisions."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from ..core.errors import CoverageError, Forbidden, NotFound
from ..core.money import sum_money
from ..core.timeutils import utcnow
from ..models.claim import Claim, ClaimLine, ClaimStatus
from ..models.policy import PolicyStatus
from ..repositories.claims import ClaimRepository
from ..repositories.policies import PolicyRepository
from ..schemas.claim import ClaimCreate, ClaimDecision
from . import audit, outbound
from .authority import check_authority
from .litigation import active_hold
from .policy_service import get_policy_snapshot
from .state_machine import transition


@dataclass(frozen=True)
class Actor:
    user_id: int
    tenant_id: int
    roles: tuple[str, ...]

    @property
    def label(self) -> str:
        return f"user:{self.user_id}"


def submit_claim(session: Session, actor: Actor, data: ClaimCreate) -> Claim:
    from ..workers.tasks.adjudication import adjudicate_claim

    policies = PolicyRepository(session)
    claims = ClaimRepository(session)

    # Cheap pre-check from the cache: reject claims on inactive policies before any writes.
    snapshot = get_policy_snapshot(session, actor.tenant_id, data.policy_number)
    if snapshot["status"] != PolicyStatus.ACTIVE.value:
        raise CoverageError(f"policy {data.policy_number} is {snapshot['status']}")

    policy = policies.get_by_number(actor.tenant_id, data.policy_number)
    if policy is None:
        raise NotFound(f"policy {data.policy_number} not found")

    claim = Claim(
        tenant_id=actor.tenant_id,
        policy_id=policy.id,
        claim_number=claims.next_claim_number(actor.tenant_id),
        status=ClaimStatus.SUBMITTED,
        incident_date=data.incident_date,
        filed_at=utcnow(),
        currency=data.currency,
        description=data.description,
        loss_latitude=data.loss_latitude,
        loss_longitude=data.loss_longitude,
        claimed_amount=sum_money(line.amount for line in data.lines),
        lines=[
            ClaimLine(code=line.code, description=line.description, amount=line.amount)
            for line in data.lines
        ],
    )
    claims.add(claim)
    session.flush()
    audit.record(
        session,
        tenant_id=actor.tenant_id,
        entity="claim",
        entity_id=claim.id,
        action="submitted",
        actor=actor.label,
        payload={"amount": str(claim.claimed_amount), "currency": claim.currency},
    )
    # Enqueue first so adjudication starts while the response is being serialised; the
    # beat sweep (adjudicate_pending) catches anything the fast path misses.
    adjudicate_claim.delay(claim.id)
    session.commit()
    return claim


def decide_claim(session: Session, actor: Actor, claim_id: int, decision: ClaimDecision) -> Claim:
    """Manual decision by an adjuster. Claims above the second-approval threshold need two
    different adjusters (SPEC §3.4)."""
    claims = ClaimRepository(session)
    claim = claims.get_for_update(claim_id, tenant_id=actor.tenant_id)
    if claim is None:
        raise NotFound(f"claim {claim_id} not found")
    if "adjuster" not in actor.roles:
        raise Forbidden("only adjusters can decide claims")
    if active_hold(session, claim.id) is not None:
        raise Forbidden(f"claim {claim.claim_number} is under legal hold")

    if not decision.approve:
        transition(claim, ClaimStatus.REJECTED)
    elif claim.status is ClaimStatus.PENDING_SECOND_APPROVAL:
        if claim.decided_by is None:
            claim.decided_by = actor.user_id
            claim.approved_amount = decision.approved_amount or claim.claimed_amount
            claim.decision_reason = decision.reason
            session.commit()
            return claim
        if claim.decided_by == actor.label:
            raise Forbidden("second approval must come from a different adjuster")
        check_authority(session, actor.tenant_id, actor.roles, claim.approved_amount or claim.claimed_amount)
        claim.second_approver = actor.user_id
        transition(claim, ClaimStatus.APPROVED)
    else:
        claim.approved_amount = decision.approved_amount or claim.claimed_amount
        check_authority(session, actor.tenant_id, actor.roles, claim.approved_amount)
        transition(claim, ClaimStatus.APPROVED)

    claim.decided_by = claim.decided_by or actor.user_id
    claim.decided_at = utcnow()
    claim.decision_reason = decision.reason
    audit.record(
        session,
        tenant_id=actor.tenant_id,
        entity="claim",
        entity_id=claim.id,
        action="approved" if decision.approve else "rejected",
        actor=actor.label,
        payload={"reason": decision.reason},
    )
    if claim.status in (ClaimStatus.APPROVED, ClaimStatus.REJECTED):
        outbound.publish(session, actor.tenant_id, f"claim.{claim.status.value}", outbound.claim_payload(claim))
    session.commit()
    return claim
