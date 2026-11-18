"""Finance reports (SPEC §8: finance role only)."""
from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ...reports.loss_ratio import loss_ratio
from ...reports.payout_report import build_payout_report
from ...services.claim_service import Actor
from ..deps import get_current_actor, get_db, require_role

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/payouts")
async def payout_report(
    start: date = Query(..., description="first day, inclusive"),
    end: date = Query(..., description="last day, inclusive"),
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if end < start:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "end before start")
    rows = build_payout_report(db.connection(), actor.tenant_id, start, end)
    return {"start": start, "end": end, "rows": rows}


@router.get("/loss-ratio")
async def loss_ratio_report(
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    # pandas work is CPU-bound; keep it off the event loop.
    return await asyncio.to_thread(loss_ratio, db.connection(), actor.tenant_id)
