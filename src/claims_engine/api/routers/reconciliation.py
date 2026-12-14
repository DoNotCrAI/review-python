"""Settlement statement reconciliation (SPEC §25)."""
from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models.reconciliation import StatementImport, UnmatchedStatementLine
from ...services.claim_service import Actor
from ...services.reconciliation import reconcile
from ..deps import get_db, require_role

router = APIRouter(prefix="/reconciliation", tags=["reconciliation"])


@router.post("/statements")
def upload_statement(
    statement_date: date = Query(...),
    file: UploadFile = File(...),
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    record = reconcile(db, file.file.read(), statement_date, "upload", actor.label)
    return {"import_id": record.id, "rows": record.rows, "matched": record.matched, "unmatched": record.unmatched}


@router.get("/statements/{import_id}/unmatched")
def unmatched(
    import_id: int,
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(select(UnmatchedStatementLine).where(UnmatchedStatementLine.import_id == import_id))
    return [
        {"transfer_id": r.transfer_id, "amount": r.amount, "currency": r.currency, "status": r.status}
        for r in rows
    ]


@router.get("/statements")
def imports(
    actor: Actor = Depends(require_role("finance")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(select(StatementImport).order_by(StatementImport.statement_date.desc()).limit(90))
    return [
        {"id": r.id, "date": r.statement_date, "rows": r.rows, "matched": r.matched, "unmatched": r.unmatched}
        for r in rows
    ]
