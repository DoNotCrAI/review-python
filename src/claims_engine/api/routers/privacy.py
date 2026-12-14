"""Data-subject requests (SPEC §16): privacy officers only."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from ...core.errors import NotFound
from ...integrations.document_store import DocumentStore
from ...models.privacy import PrivacyRequest, PrivacyRequestStatus
from ...schemas.privacy import PrivacyRequestIn, PrivacyRequestOut
from ...services import privacy
from ...services.claim_service import Actor
from ..deps import get_db, require_role

router = APIRouter(prefix="/privacy-requests", tags=["privacy"])


@router.post("", response_model=PrivacyRequestOut, status_code=status.HTTP_202_ACCEPTED)
def create(
    body: PrivacyRequestIn,
    actor: Actor = Depends(require_role("privacy_officer")),
    db: Session = Depends(get_db),
) -> PrivacyRequestOut:
    from ...workers.tasks.privacy import process_privacy_request

    request = privacy.create_request(db, actor.tenant_id, body.kind, body.subject_email, actor.label)
    process_privacy_request.delay(request.id)
    return PrivacyRequestOut.model_validate(request)


@router.get("/{request_id}", response_model=PrivacyRequestOut)
def get(
    request_id: int,
    actor: Actor = Depends(require_role("privacy_officer")),
    db: Session = Depends(get_db),
) -> PrivacyRequestOut:
    request = db.get(PrivacyRequest, request_id)
    if request is None or request.tenant_id != actor.tenant_id:
        raise NotFound(f"privacy request {request_id} not found")
    out = PrivacyRequestOut.model_validate(request)
    if request.status is PrivacyRequestStatus.COMPLETED and request.result_key:
        out.download_url = DocumentStore().presigned_url(
            request.result_key, expires_s=int(privacy.EXPORT_LINK_TTL.total_seconds())
        )
    return out
