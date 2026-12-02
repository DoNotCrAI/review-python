"""Internal operations endpoints, protected by the internal API key."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ...models.claim import ClaimStatus
from ...repositories.claims import ClaimRepository
from ...services.impersonation import impersonation_token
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


class ImpersonationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_email: str = Field(min_length=3, max_length=320)
    support_engineer: str = Field(min_length=2, max_length=100)
    reason: str = Field(min_length=10, max_length=2000)


@router.post("/impersonate")
def impersonate(body: ImpersonationIn, db: Session = Depends(get_db)) -> dict[str, object]:
    user, token = impersonation_token(db, body.user_email, body.support_engineer, body.reason)
    return {"user_id": user.id, "tenant_id": user.tenant_id, "access_token": token, "token_type": "bearer"}
