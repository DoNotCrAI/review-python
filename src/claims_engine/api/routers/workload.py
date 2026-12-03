"""Adjuster workload (SPEC §29): claims supervisors assign and rebalance."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from ...services import workload
from ...services.claim_service import Actor
from ..deps import get_db, require_role

router = APIRouter(prefix="/workload", tags=["workload"])


class AssignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: int | None = None


@router.get("")
def overview(
    actor: Actor = Depends(require_role("claims_supervisor")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    counts = workload.open_counts(db, actor.tenant_id)
    return [
        {"user_id": u.id, "email": u.email, "open_claims": counts[u.id]}
        for u in workload.adjusters(db, actor.tenant_id)
    ]


@router.post("/claims/{claim_id}/assign")
def assign(
    claim_id: int,
    body: AssignIn,
    actor: Actor = Depends(require_role("claims_supervisor")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    claim = workload.assign(db, actor.tenant_id, claim_id, body.user_id, actor.label)
    return {"claim_id": claim.id, "assigned_to": claim.assigned_to}


@router.post("/rebalance")
def rebalance(
    actor: Actor = Depends(require_role("claims_supervisor")),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    return {"moved": workload.rebalance(db, actor.tenant_id, actor.label)}
