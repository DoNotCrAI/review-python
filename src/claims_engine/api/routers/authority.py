"""Approval authority matrix (SPEC 3.8) and claim reopening (SPEC 3.7)."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ...schemas.claim import ClaimOut
from ...services import authority, reopening
from ...services.claim_service import Actor
from ..deps import get_current_actor, get_db, require_role
from .claims import to_out

router = APIRouter(tags=["authority"])


class AuthorityIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")


class ReopenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=10, max_length=2000)


@router.get("/authority")
def matrix(
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return [
        {"role": a.role, "currency": a.currency, "max_amount": str(a.max_amount)}
        for a in authority.authorities(db, actor.tenant_id)
    ]


@router.put("/authority/{role}")
def set_authority(
    role: str,
    body: AuthorityIn,
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    row = authority.set_authority(db, actor.tenant_id, role, body.max_amount, body.currency, actor.label)
    return {"role": row.role, "currency": row.currency, "max_amount": str(row.max_amount)}


@router.post("/claims/{claim_id}/reopen", response_model=ClaimOut)
def reopen(
    claim_id: int,
    body: ReopenIn,
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> ClaimOut:
    return to_out(reopening.reopen(db, actor, claim_id, body.reason))
