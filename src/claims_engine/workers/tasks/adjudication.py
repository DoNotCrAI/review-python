from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from ...core.config import Settings
from ...core.logging import get_logger
from ...core.timeutils import utcnow
from ...db.session import SessionLocal, session_scope
from ...models.claim import Claim, ClaimStatus
from ...repositories.claims import ClaimRepository
from ...services import audit
from ...services.adjudication import Decision, adjudicate
from ...models.rule import RuleAction
from ...services.feature_flags import is_enabled
from ...services.rules import active_rules, run_rules
from ...services.state_machine import transition
from ...services.tenant_config import effective_settings
from ..celery_app import celery_app
from .notifications import notify_status

logger = get_logger(__name__)


def _apply(session: Session, claim: Claim, decision: Decision) -> None:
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


def _decide(session: Session, claim: Claim, settings: Settings) -> Decision:
    decision = adjudicate(claim, claim.policy, settings)
    hits = []
    if is_enabled(session, "tenant_rules", claim.tenant_id):
        hits = run_rules(active_rules(session, claim.tenant_id), claim, claim.policy)
    if any(h.action is RuleAction.REJECT for h in hits):
        decision = Decision(ClaimStatus.REJECTED, None, tuple(f"rule:{h.name}" for h in hits))
    elif decision.outcome is ClaimStatus.APPROVED and any(h.action is RuleAction.REVIEW for h in hits):
        decision = Decision(ClaimStatus.UNDER_REVIEW, None, tuple(f"rule:{h.name}" for h in hits))
    flags = [f"rule:{h.name}" for h in hits if h.action is RuleAction.FLAG]
    if flags:
        claim.fraud_flags = sorted(set(claim.fraud_flags or []) | set(flags))
    _apply(session, claim, decision)
    return decision


@celery_app.task(name="claims.adjudicate_claim")
def adjudicate_claim(claim_id: int) -> str:
    with session_scope() as session:
        claim = session.scalars(select(Claim).where(Claim.id == claim_id).with_for_update()).first()
        if claim is None:
            logger.warning("adjudicate_claim_missing", claim_id=claim_id)
            return "missing"
        if claim.status is not ClaimStatus.SUBMITTED:
            return "already_decided"
        outcome = _decide(session, claim, effective_settings(claim.tenant_id)).outcome.value

    notify_status.delay(claim_id, outcome)
    return outcome


@celery_app.task(
    name="claims.adjudicate_pending",
    bind=True,
    autoretry_for=(OperationalError,),
    retry_backoff=True,
    max_retries=5,
)
def adjudicate_pending(self, batch_size: int = 200) -> int:  # type: ignore[no-untyped-def]
    """Sweep SUBMITTED claims in batches. Several workers can run this at once: rows are
    claimed with SKIP LOCKED so each claim is processed by exactly one worker."""
    session = SessionLocal()
    decided = 0
    try:
        for claim in ClaimRepository(session).submitted_batch(batch_size):
            decision = _decide(session, claim, effective_settings(claim.tenant_id))
            notify_status.delay(claim.id, decision.outcome.value)
            decided += 1
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
    logger.info("adjudicate_pending_done", decided=decided)
    return decided
