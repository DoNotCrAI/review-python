from __future__ import annotations

from sqlalchemy import select

from ...core.config import get_settings
from ...core.logging import get_logger
from ...core.timeutils import utcnow
from ...db.session import session_scope
from ...models.claim import Claim, ClaimStatus
from ...services import audit
from ...services.adjudication import adjudicate
from ...services.state_machine import transition
from ..celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(name="claims.adjudicate_claim")
def adjudicate_claim(claim_id: int) -> str:
    settings = get_settings()
    with session_scope() as session:
        claim = session.scalars(select(Claim).where(Claim.id == claim_id).with_for_update()).first()
        if claim is None:
            logger.warning("adjudicate_claim_missing", claim_id=claim_id)
            return "missing"
        if claim.status is not ClaimStatus.SUBMITTED:
            return "already_decided"

        decision = adjudicate(claim, claim.policy, settings)
        transition(claim, decision.outcome)
        if decision.approved_amount is not None:
            claim.approved_amount = decision.approved_amount
        claim.decided_at = utcnow() if decision.outcome is ClaimStatus.APPROVED else None
        claim.decision_reason = ", ".join(decision.reasons)
        audit.record(
            session,
            tenant_id=claim.tenant_id,
            entity="claim",
            entity_id=claim.id,
            action=f"auto_{decision.outcome.value}",
            actor="system:adjudicator",
            payload={"reasons": list(decision.reasons)},
        )
        outcome = decision.outcome.value

    from .notifications import notify_status

    notify_status.delay(claim_id, outcome)
    return outcome
