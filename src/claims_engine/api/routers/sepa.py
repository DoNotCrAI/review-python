"""SEPA batch download for finance (SPEC §35)."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ...services.claim_service import Actor
from ...services.sepa import export_batch
from ..deps import get_db, require_role

router = APIRouter(prefix="/payments/sepa", tags=["payments"])


@router.post("/batch")
def download_batch(
    debtor_iban: str = Query(min_length=15, max_length=34),
    day: date | None = None,
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> Response:
    batch = export_batch(db, actor.tenant_id, debtor_iban, day or date.today())
    return Response(
        content=batch.xml,
        media_type="application/xml",
        headers={
            "Content-Disposition": f'attachment; filename="{batch.message_id}.xml"',
            "X-Batch-Count": str(batch.count),
            "X-Batch-Total": str(batch.total),
        },
    )
