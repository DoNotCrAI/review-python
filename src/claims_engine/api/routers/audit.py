"""Audit trail export for compliance officers (SPEC §19)."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ...services import audit
from ...services.audit_export import csv_rows, iter_events
from ...services.claim_service import Actor
from ..deps import get_db, require_role

router = APIRouter(prefix="/audit", tags=["audit"])

MAX_RANGE_DAYS = 366


@router.get("/export.csv")
def export_csv(
    start: date = Query(...),
    end: date = Query(...),
    tenant_id: int | None = Query(default=None, description="defaults to the caller's tenant"),
    entity: str | None = Query(default=None, max_length=64),
    actor: Actor = Depends(require_role("compliance")),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    if end < start or (end - start).days > MAX_RANGE_DAYS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "invalid date range")
    target_tenant = tenant_id or actor.tenant_id

    audit.record(
        db,
        tenant_id=actor.tenant_id,
        entity="audit_export",
        entity_id=target_tenant,
        action="exported",
        actor=actor.label,
        payload={"start": start.isoformat(), "end": end.isoformat(), "entity": entity},
    )
    db.commit()

    filename = f"audit-{target_tenant}-{start.isoformat()}-{end.isoformat()}.csv"
    return StreamingResponse(
        csv_rows(iter_events(db, target_tenant, start, end, entity)),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
