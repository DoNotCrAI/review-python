"""Internal operations endpoints, protected by the internal API key."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ...models.claim import ClaimStatus
from ...repositories.claims import ClaimRepository
from ...workers.tasks.adjudication import adjudicate_claim
from ..deps import get_db, require_internal_key

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_internal_key)])


@router.get("/claims/stuck")
def stuck_claims(
    older_than_minutes: int = Query(default=30, ge=5, le=10_080),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    claims = ClaimRepository(db).stuck_in_status(ClaimStatus.SUBMITTED, older_than_minutes)
    return [{"id": c.id, "tenant_id": c.tenant_id, "claim_number": c.claim_number} for c in claims]


@router.post("/claims/{claim_id}/readjudicate")
def readjudicate(claim_id: int) -> dict[str, object]:
    adjudicate_claim.delay(claim_id)
    return {"queued": claim_id}
