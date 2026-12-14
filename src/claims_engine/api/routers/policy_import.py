"""Bulk policy import (SPEC §17): underwriters upload the policy-admin CSV export."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from ...core.cache import cache_get, cache_set
from ...services.claim_service import Actor
from ...services.policy_import import ImportResult, RowError, errors_csv, import_policies
from ..deps import get_db, require_role

router = APIRouter(prefix="/policy-imports", tags=["policies"])


@router.post("", status_code=status.HTTP_201_CREATED)
def upload(
    file: UploadFile = File(...),
    actor: Actor = Depends(require_role("underwriter")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "upload a .csv file")
    try:
        result: ImportResult = import_policies(db, actor.tenant_id, file.file.read(), actor.label)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    import_id = f"{actor.tenant_id}-{abs(hash((file.filename, result.total)))}"
    cache_set(f"policy-import:{import_id}", [e.__dict__ for e in result.errors], ttl_seconds=86400)
    return {
        "import_id": import_id,
        "created": result.created,
        "updated": result.updated,
        "errors": len(result.errors),
    }


@router.get("/{import_id}/errors.csv", response_class=PlainTextResponse)
def download_errors(
    import_id: str,
    actor: Actor = Depends(require_role("underwriter")),
) -> PlainTextResponse:
    cached = cache_get(f"policy-import:{import_id}")
    if cached is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "import not found or expired")
    errors = [RowError(**item) for item in cached]
    return PlainTextResponse(
        errors_csv(errors),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{import_id}-errors.csv"'},
    )
