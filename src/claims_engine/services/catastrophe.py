"""Catastrophe (CAT) events: tagging, CAT deductible and fast-track approvals (SPEC §20)."""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import Conflict, NotFound
from ..core.money import percent_of
from ..core.timeutils import utcnow
from ..models.catastrophe import CatastropheEvent
from ..models.claim import Claim, ClaimStatus
from ..models.policy import Policy
from ..schemas.catastrophe import CatastropheIn
from . import audit
from .state_machine import transition

TAGGABLE = (ClaimStatus.SUBMITTED, ClaimStatus.UNDER_REVIEW)


def declare(session: Session, tenant_id: int, data: CatastropheIn, actor: str) -> CatastropheEvent:
    existing = session.scalars(
        select(CatastropheEvent).where(
            CatastropheEvent.tenant_id == tenant_id, CatastropheEvent.code == data.code
        )
    ).first()
    if existing is not None:
        raise Conflict(f"catastrophe {data.code} already declared")
    event = CatastropheEvent(tenant_id=tenant_id, **data.model_dump())
    session.add(event)
    session.flush()
    audit.record(
        session,
        tenant_id=tenant_id,
        entity="catastrophe",
        entity_id=event.id,
        action="declared",
        actor=actor,
        payload={"code": data.code, "peril": data.peril.value},
    )
    session.commit()
    return event


def in_event(event: CatastropheEvent, claim: Claim) -> bool:
    if claim.loss_latitude is None or claim.loss_longitude is None:
        return False
    if not (event.start_date <= claim.incident_date < event.end_date):
        return False
    return (
        event.min_lat <= claim.loss_longitude <= event.max_lat
        and event.min_lon <= claim.loss_latitude <= event.max_lon
    )


def cat_deductible(policy: Policy, event: CatastropheEvent) -> Decimal:
    """CAT deductible replaces the regular deductible when it is higher."""
    return max(policy.deductible, percent_of(policy.annual_limit, event.deductible_pct))


def tag_claims(session: Session, tenant_id: int, event_id: int, actor: str) -> tuple[int, int]:
    event = session.get(CatastropheEvent, event_id)
    if event is None or event.tenant_id != tenant_id:
        raise NotFound(f"catastrophe {event_id} not found")

    claims = session.scalars(select(Claim).where(Claim.tenant_id == tenant_id)).all()
    tagged = fast_tracked = 0
    for claim in claims:
        if claim.status not in TAGGABLE or claim.catastrophe_id is not None:
            continue
        if not in_event(event, claim):
            continue
        claim.catastrophe_id = event.id
        tagged += 1
        if claim.claimed_amount <= event.fast_track_limit:
            # Fast track: customers in a disaster area get paid without waiting for review.
            claim.approved_amount = claim.claimed_amount
            claim.decided_at = utcnow()
            claim.decision_reason = f"cat_fast_track:{event.code}"
            transition(claim, ClaimStatus.APPROVED)
            fast_tracked += 1

    audit.record(
        session,
        tenant_id=tenant_id,
        entity="catastrophe",
        entity_id=event.id,
        action="claims_tagged",
        actor=actor,
        payload={"tagged": tagged, "fast_tracked": fast_tracked},
    )
    session.commit()
    return tagged, fast_tracked
