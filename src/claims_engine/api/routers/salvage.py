"""Salvage (SPEC §34)."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ...services import salvage
from ...services.claim_service import Actor
from ..deps import get_db, require_role

router = APIRouter(tags=["salvage"])


class SalvageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=3, max_length=500)
    vin: str | None = None
    estimated_value: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    auction_fee_pct: Decimal = Field(default=Decimal("10.00"), ge=0, le=100)


class SaleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sale_price: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    buyer: str = Field(min_length=2, max_length=200)


def _out(item: Any) -> dict[str, Any]:
    return {
        "id": item.id,
        "claim_id": item.claim_id,
        "status": item.status.value,
        "estimated_value": str(item.estimated_value),
        "sale_price": str(item.sale_price) if item.sale_price is not None else None,
        "buyer": item.buyer,
    }


@router.post("/claims/{claim_id}/salvage", status_code=status.HTTP_201_CREATED)
def list_item(
    claim_id: int,
    body: SalvageIn,
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return _out(salvage.list_item(db, actor.tenant_id, claim_id, actor=actor.label, **body.model_dump()))


@router.post("/salvage/{item_id}/sale")
def record_sale(
    item_id: int,
    body: SaleIn,
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return _out(salvage.record_sale(db, actor.tenant_id, item_id, actor=actor.label, **body.model_dump()))


@router.post("/salvage/{item_id}/retain")
def retain(
    item_id: int,
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    return {"approved_amount": str(salvage.retain(db, actor.tenant_id, item_id, actor.label))}


@router.get("/salvage")
def open_items(
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return [_out(i) for i in salvage.open_items(db, actor.tenant_id)]
