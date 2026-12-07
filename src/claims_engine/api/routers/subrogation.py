"""Subrogation cases (SPEC §33): adjusters open cases, finance books settlements."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ...services import subrogation
from ...services.claim_service import Actor
from ..deps import get_db, require_role

router = APIRouter(tags=["subrogation"])


class CaseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    liable_party: str = Field(min_length=2, max_length=200)
    liable_insurer: str = Field(default="", max_length=200)
    liable_reference: str = Field(default="", max_length=64)


class SettlementIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)


def _out(case: Any) -> dict[str, Any]:
    return {
        "id": case.id,
        "claim_id": case.claim_id,
        "status": case.status.value,
        "currency": case.currency,
        "demanded_amount": str(case.demanded_amount),
        "deductible_share": str(case.deductible_share),
        "limitation_date": case.limitation_date.isoformat(),
        "demand_letter": case.demand_letter,
    }


@router.post("/claims/{claim_id}/subrogation", status_code=status.HTTP_201_CREATED)
def open_case(
    claim_id: int,
    body: CaseIn,
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    case = subrogation.open_case(db, actor.tenant_id, claim_id, actor=actor.label, **body.model_dump())
    return _out(case)


@router.post("/subrogation/{case_id}/demand")
def send_demand(
    case_id: int,
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return _out(subrogation.send_demand(db, actor.tenant_id, case_id, actor.label))


@router.post("/subrogation/{case_id}/settle")
def settle(
    case_id: int,
    body: SettlementIn,
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    split = subrogation.settle(db, actor.tenant_id, case_id, body.amount, actor.label)
    return {"insurer": str(split.insurer), "policyholder": str(split.policyholder)}


@router.get("/subrogation/due")
def due(
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return [_out(c) for c in subrogation.due_soon(db, actor.tenant_id, date.today())]
