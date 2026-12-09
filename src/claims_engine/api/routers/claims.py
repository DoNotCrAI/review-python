from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ...core.errors import NotFound
from ...core.money import sum_money
from ...models.claim import Claim, ClaimStatus
from ...repositories.claims import ClaimRepository
from ...schemas.claim import ClaimCreate, ClaimDecision, ClaimLineOut, ClaimOut
from ...schemas.common import Page
from ...services import claim_service, duplicates, timeline
from ...services.claim_service import Actor
from ..deps import get_current_actor, get_db, require_role

router = APIRouter(prefix="/claims", tags=["claims"])


def to_out(claim: Claim) -> ClaimOut:
    return ClaimOut(
        id=claim.id,
        claim_number=claim.claim_number,
        status=claim.status,
        policy_number=claim.policy.policy_number,
        holder_name=claim.policy.holder_name,
        incident_date=claim.incident_date,
        filed_at=claim.filed_at,
        currency=claim.currency,
        claimed_amount=claim.claimed_amount,
        approved_amount=claim.approved_amount,
        payout_amount=claim.payout_amount,
        payments_total=sum_money(p.amount for p in claim.payments) if claim.payments else Decimal("0.00"),
        lines=[ClaimLineOut.model_validate(line) for line in claim.lines],
    )


@router.post("", response_model=ClaimOut, status_code=status.HTTP_201_CREATED)
def submit(
    body: ClaimCreate,
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> ClaimOut:
    claim = claim_service.submit_claim(db, actor, body)
    out = to_out(claim)
    duplicates.check_in_background(db, claim)
    return out


@router.get("", response_model=Page[ClaimOut])
def list_claims(
    status_filter: ClaimStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=get_settings().default_page_size, ge=1),
    offset: int = Query(default=0, ge=0),
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> Page[ClaimOut]:
    repo = ClaimRepository(db)
    items = repo.list(actor.tenant_id, status=status_filter, limit=limit, offset=offset)
    total = repo.count(actor.tenant_id, status=status_filter)
    return Page(items=[to_out(c) for c in items], total=total, limit=limit, offset=offset)


@router.get("/search", response_model=list[ClaimOut])
def search_claims(
    q: str = Query(min_length=2, max_length=100),
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> list[ClaimOut]:
    return [to_out(c) for c in ClaimRepository(db).search(actor.tenant_id, q)]


@router.get("/{claim_id}", response_model=ClaimOut)
def get_claim(
    claim_id: int,
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> ClaimOut:
    claim = ClaimRepository(db).get(claim_id, tenant_id=actor.tenant_id)
    if claim is None:
        raise NotFound(f"claim {claim_id} not found")
    return to_out(claim)


@router.post("/{claim_id}/decision", response_model=ClaimOut)
def decide(
    claim_id: int,
    body: ClaimDecision,
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> ClaimOut:
    claim = claim_service.decide_claim(db, actor, claim_id, body)
    return to_out(claim)


@router.get("/{claim_id}/timeline")
def claim_timeline(
    claim_id: int,
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    return [
        {"at": e.at.isoformat(), "kind": e.kind, "summary": e.summary, "data": e.data}
        for e in timeline.timeline(db, actor, claim_id)
    ]
