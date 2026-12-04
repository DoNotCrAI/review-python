"""Litigation and legal holds (SPEC §33)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import Conflict, NotFound
from ..core.timeutils import utcnow
from ..models.claim import Claim
from ..models.litigation import LegalHold
from ..models.reserve import ReserveKind
from . import audit
from .reserve_service import set_reserve


def active_hold(session: Session, claim_id: int) -> LegalHold | None:
    stmt = select(LegalHold).where(LegalHold.claim_id == claim_id, LegalHold.released_at.is_(None))
    return session.scalars(stmt).first()


def place_hold(
    session: Session,
    tenant_id: int,
    claim_id: int,
    *,
    case_reference: str,
    court: str,
    opened_on: date,
    reason: str,
    legal_reserve: Decimal | None,
    actor: str,
    roles: tuple[str, ...],
) -> LegalHold:
    claim = session.get(Claim, claim_id)
    if claim is None or claim.tenant_id != tenant_id:
        raise NotFound(f"claim {claim_id} not found")
    if active_hold(session, claim.id) is not None:
        raise Conflict(f"claim {claim.claim_number} already has an active hold")
    hold = LegalHold(
        tenant_id=tenant_id,
        claim_id=claim.id,
        case_reference=case_reference,
        court=court,
        opened_on=opened_on,
        reason=reason,
        placed_by=actor,
    )
    session.add(hold)
    session.flush()
    audit.record(
        session, tenant_id=tenant_id, entity="claim", entity_id=claim.id, action="legal_hold_placed",
        actor=actor, payload={"hold_id": hold.id, "case_reference": case_reference},
    )
    if legal_reserve is not None:
        set_reserve(
            session, tenant_id, claim.id, kind=ReserveKind.EXPENSE, amount=legal_reserve,
            reason=f"legal costs {case_reference}", actor=actor, roles=roles,
        )
    else:
        session.commit()
    return hold


def release_hold(session: Session, tenant_id: int, hold_id: int, actor: str) -> LegalHold:
    hold = session.get(LegalHold, hold_id)
    if hold is None or hold.tenant_id != tenant_id:
        raise NotFound(f"hold {hold_id} not found")
    if hold.released_at is not None:
        raise Conflict("hold already released")
    hold.released_at = utcnow()
    hold.released_by = actor
    audit.record(
        session, tenant_id=tenant_id, entity="claim", entity_id=hold.claim_id, action="legal_hold_released",
        actor=actor, payload={"hold_id": hold.id},
    )
    session.commit()
    return hold
