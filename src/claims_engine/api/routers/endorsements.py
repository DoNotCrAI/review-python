"""Policy endorsements (SPEC §32): underwriters."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models.endorsement import Endorsement
from ...services.claim_service import Actor
from ...services.endorsements import endorse
from ..deps import get_db, require_role

router = APIRouter(tags=["policies"])


class EndorsementIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    effective_date: date
    annual_limit: Decimal | None = Field(default=None, gt=0)
    deductible: Decimal | None = Field(default=None, ge=0)
    annual_premium: Decimal | None = Field(default=None, ge=0)


@router.post("/policies/{policy_id}/endorsements", status_code=status.HTTP_201_CREATED)
def create(
    policy_id: int,
    body: EndorsementIn,
    actor: Actor = Depends(require_role("underwriter")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    changes = body.model_dump(exclude={"effective_date"}, exclude_none=True)
    endorsement = endorse(db, actor.tenant_id, policy_id, body.effective_date, changes, actor.label)
    return {
        "id": endorsement.id,
        "effective_date": endorsement.effective_date,
        "premium_adjustment": endorsement.premium_adjustment,
    }


@router.get("/policies/{policy_id}/endorsements")
def history(
    policy_id: int,
    actor: Actor = Depends(require_role("underwriter")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(Endorsement)
        .where(Endorsement.tenant_id == actor.tenant_id, Endorsement.policy_id == policy_id)
        .order_by(Endorsement.effective_date)
    )
    return [
        {"id": e.id, "effective_date": e.effective_date, "changes": e.changes, "previous": e.previous,
         "premium_adjustment": e.premium_adjustment}
        for e in rows
    ]
