from __future__ import annotations

from ...core.logging import get_logger
from ...db.session import session_scope
from ...integrations.document_store import DocumentStore
from ...models.privacy import PrivacyRequest, PrivacyRequestKind, PrivacyRequestStatus
from ...services.privacy import process_erasure, process_export
from ..celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(name="claims.process_privacy_request", bind=True, max_retries=3, default_retry_delay=300)
def process_privacy_request(self, request_id: int) -> str:  # type: ignore[no-untyped-def]
    with session_scope() as session:
        request = session.get(PrivacyRequest, request_id)
        if request is None:
            return "missing"
        if request.status in (PrivacyRequestStatus.COMPLETED, PrivacyRequestStatus.REFUSED):
            return request.status.value
        request.status = PrivacyRequestStatus.PROCESSING
        session.flush()
        try:
            if request.kind is PrivacyRequestKind.EXPORT:
                process_export(session, request, DocumentStore())
            else:
                process_erasure(session, request)
        except Exception as exc:
            logger.exception("privacy_request_failed", extra={"request_id": request_id})
            raise self.retry(exc=exc)
        return request.status.value
