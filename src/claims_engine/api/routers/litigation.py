"""Legal holds (SPEC §33)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ...services import litigation
from ...services.claim_service import Actor
from ..deps import get_db, require_role

router = APIRouter(tags=["litigation"])


class HoldIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_reference: str = Field(min_length=3, max_length=64)
    court: str = Field(default="", max_length=200)
    opened_on: date
    reason: str = Field(min_length=10, max_length=5000)
    legal_reserve: Decimal | None = Field(default=None, ge=0)


@router.post("/claims/{claim_id}/legal-holds", status_code=status.HTTP_201_CREATED)
def place(
    claim_id: int,
    body: HoldIn,
    actor: Actor = Depends(require_role("legal")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    hold = litigation.place_hold(
        db, actor.tenant_id, claim_id, case_reference=body.case_reference, court=body.court,
        opened_on=body.opened_on, reason=body.reason, legal_reserve=body.legal_reserve,
        actor=actor.label, roles=actor.roles,
    )
    return {"hold_id": hold.id, "claim_id": hold.claim_id}


@router.post("/legal-holds/{hold_id}/release")
def release(
    hold_id: int,
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    hold = litigation.release_hold(db, actor.tenant_id, hold_id, actor.label)
    return {"hold_id": hold.id, "released_at": hold.released_at}
