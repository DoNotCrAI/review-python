from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, HttpUrl
from sqlalchemy.orm import Session

from ...core.errors import NotFound
from ...integrations.document_store import DocumentStore
from ...repositories.claims import ClaimRepository
from ...services.attachments import (
    AttachmentRejected,
    fetch_evidence,
    local_path,
    parse_sidecar,
    store_attachment,
)
from ...services.claim_service import Actor
from ..deps import get_current_actor, get_db

router = APIRouter(prefix="/claims/{claim_id}/attachments", tags=["attachments"])


class AttachmentOut(BaseModel):
    id: int
    filename: str
    content_type: str
    size_bytes: int
    meta: dict


class EvidenceLink(BaseModel):
    url: HttpUrl
    filename: str


def _claim_or_404(db: Session, claim_id: int):
    claim = ClaimRepository(db).get(claim_id)
    if claim is None:
        raise NotFound(f"claim {claim_id} not found")
    return claim


@router.post("", response_model=AttachmentOut, status_code=status.HTTP_201_CREATED)
async def upload(
    claim_id: int,
    file: UploadFile = File(...),
    sidecar: UploadFile | None = File(default=None),
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> AttachmentOut:
    claim = _claim_or_404(db, claim_id)
    data = await file.read()
    meta = parse_sidecar(await sidecar.read()) if sidecar is not None else {}
    try:
        attachment = store_attachment(
            db,
            DocumentStore(),
            claim=claim,
            uploaded_by=actor.user_id,
            filename=file.filename or "upload.bin",
            content_type=file.content_type or "application/octet-stream",
            data=data,
            meta=meta,
        )
    except AttachmentRejected as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    db.commit()
    return AttachmentOut(
        id=attachment.id,
        filename=attachment.filename,
        content_type=attachment.content_type,
        size_bytes=attachment.size_bytes,
        meta=attachment.meta,
    )


@router.post("/from-url", response_model=AttachmentOut, status_code=status.HTTP_201_CREATED)
def upload_from_url(
    claim_id: int,
    body: EvidenceLink,
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> AttachmentOut:
    claim = _claim_or_404(db, claim_id)
    data, content_type = fetch_evidence(str(body.url))
    try:
        attachment = store_attachment(
            db,
            DocumentStore(),
            claim=claim,
            uploaded_by=actor.user_id,
            filename=body.filename,
            content_type=content_type,
            data=data,
            meta={"source_url": str(body.url)},
        )
    except AttachmentRejected as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    db.commit()
    return AttachmentOut(
        id=attachment.id,
        filename=attachment.filename,
        content_type=attachment.content_type,
        size_bytes=attachment.size_bytes,
        meta=attachment.meta,
    )


@router.get("/{filename}")
def download(
    claim_id: int,
    filename: str,
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> FileResponse:
    _claim_or_404(db, claim_id)
    return FileResponse(local_path(actor.tenant_id, filename))
