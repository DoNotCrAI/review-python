"""Reserves, recoveries and the incurred report (SPEC §13)."""
from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from ...reports.incurred_report import incurred_by_month
from ...repositories.reserves import RecoveryRepository, ReserveRepository
from ...schemas.reserve import (
    RecoveryIn,
    RecoveryOut,
    RecoveryReceipt,
    ReserveChange,
    ReserveEntryOut,
    ReserveSummary,
)
from ...services import reserve_service
from ...services.claim_service import Actor
from ..deps import get_current_actor, get_db, require_role

router = APIRouter(tags=["reserves"])


@router.post(
    "/claims/{claim_id}/reserves", response_model=ReserveEntryOut, status_code=status.HTTP_201_CREATED
)
def change_reserve(
    claim_id: int,
    body: ReserveChange,
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> ReserveEntryOut:
    entry = reserve_service.set_reserve(
        db,
        actor.tenant_id,
        claim_id,
        kind=body.kind,
        amount=body.amount,
        reason=body.reason,
        actor=actor.label,
        roles=actor.roles,
    )
    return ReserveEntryOut.model_validate(entry)


@router.get("/claims/{claim_id}/reserves", response_model=list[ReserveEntryOut])
def reserve_history(
    claim_id: int,
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> list[ReserveEntryOut]:
    return [ReserveEntryOut.model_validate(e) for e in ReserveRepository(db).history(actor.tenant_id, claim_id)]


@router.get("/claims/{claim_id}/reserves/summary", response_model=ReserveSummary)
def reserve_summary(
    claim_id: int,
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> ReserveSummary:
    return reserve_service.summary(db, actor.tenant_id, claim_id)


@router.post(
    "/claims/{claim_id}/recoveries", response_model=RecoveryOut, status_code=status.HTTP_201_CREATED
)
def register_recovery(
    claim_id: int,
    body: RecoveryIn,
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> RecoveryOut:
    return RecoveryOut.model_validate(
        reserve_service.register_recovery(db, actor.tenant_id, claim_id, body, actor.label)
    )


@router.get("/claims/{claim_id}/recoveries", response_model=list[RecoveryOut])
def list_recoveries(
    claim_id: int,
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> list[RecoveryOut]:
    return [RecoveryOut.model_validate(r) for r in RecoveryRepository(db).for_claim(actor.tenant_id, claim_id)]


@router.post("/recoveries/{recovery_id}/receive", response_model=RecoveryOut)
def receive(
    recovery_id: int,
    body: RecoveryReceipt,
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> RecoveryOut:
    return RecoveryOut.model_validate(
        reserve_service.receive_recovery(db, actor.tenant_id, recovery_id, body.received_amount, actor.label)
    )


@router.post("/recoveries/{recovery_id}/write-off", response_model=RecoveryOut)
def write_off(
    recovery_id: int,
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> RecoveryOut:
    return RecoveryOut.model_validate(
        reserve_service.write_off_recovery(db, actor.tenant_id, recovery_id, actor.label)
    )


@router.get("/reports/incurred")
def incurred_report(
    as_of: date = Query(default_factory=date.today),
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return {"as_of": as_of, "rows": incurred_by_month(db.connection(), actor.tenant_id, as_of)}
