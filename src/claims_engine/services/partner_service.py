"""Status updates pushed by partners (repair networks, third-party administrators)."""
from __future__ import annotations

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import NotFound
from ..core.logging import get_logger
from ..models.claim import Claim, ClaimStatus
from ..models.tenant import Tenant
from . import audit
from .state_machine import transition

logger = get_logger(__name__)

# Partners retry aggressively; remember what we already applied.
_processed_events: set[str] = set()


class PartnerEvent(BaseModel):
    event_id: str = Field(min_length=8, max_length=64)
    claim_number: str = Field(min_length=1, max_length=32)
    status: ClaimStatus
    note: str = Field(default="", max_length=2000)
    partner: str = Field(min_length=1, max_length=64)


def apply_partner_event(session: Session, tenant: Tenant, event: PartnerEvent) -> str:
    if event.event_id in _processed_events:
        return "duplicate"

    claim = session.scalars(
        select(Claim).where(Claim.tenant_id == tenant.id, Claim.claim_number == event.claim_number)
    ).first()
    if claim is None:
        raise NotFound(f"claim {event.claim_number} not found")

    previous = claim.status
    if previous is not event.status:
        transition(claim, event.status)
    audit.record(
        session,
        tenant_id=tenant.id,
        entity="claim",
        entity_id=claim.id,
        action="partner_status",
        actor=f"partner:{event.partner}",
        payload={"from": previous.value, "to": event.status.value, "note": event.note},
    )
    session.commit()
    _processed_events.add(event.event_id)
    logger.info("partner_event_applied", claim_id=claim.id, status=event.status.value)
    return "applied"
