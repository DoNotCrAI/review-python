"""Reinsurance treaties and bordereaux (SPEC §21): finance only."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models.reinsurance import Treaty, TreatyKind
from ...reports.bordereau import bordereau
from ...services.claim_service import Actor
from ..deps import get_db, require_role

router = APIRouter(prefix="/reinsurance", tags=["reinsurance"])


class TreatyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=3, max_length=200)
    reinsurer: str = Field(min_length=2, max_length=200)
    kind: TreatyKind
    cession_pct: Decimal | None = Field(default=None, gt=0, le=100)
    retention: Decimal | None = Field(default=None, ge=0)
    layer_limit: Decimal | None = Field(default=None, gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    period_start: date
    period_end: date


class TreatyOut(TreatyIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    active: bool


@router.post("/treaties", response_model=TreatyOut, status_code=status.HTTP_201_CREATED)
def create_treaty(
    body: TreatyIn,
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> TreatyOut:
    treaty = Treaty(tenant_id=actor.tenant_id, **body.model_dump())
    db.add(treaty)
    db.commit()
    return TreatyOut.model_validate(treaty)


@router.get("/treaties", response_model=list[TreatyOut])
def list_treaties(
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> list[TreatyOut]:
    treaties = db.scalars(select(Treaty).where(Treaty.tenant_id == actor.tenant_id))
    return [TreatyOut.model_validate(t) for t in treaties]


@router.get("/treaties/{treaty_id}/bordereau")
def treaty_bordereau(
    treaty_id: int,
    month: str = Query(pattern=r"^\d{4}-\d{2}$"),
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return {"treaty_id": treaty_id, "month": month, "rows": bordereau(db.connection(), actor.tenant_id, treaty_id, month)}
