from __future__ import annotations

from ...core.logging import get_logger
from ...db.session import session_scope
from ...models.attachment import Attachment
from ...services.extraction import extract_attachment
from ..celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(name="claims.extract_document", soft_time_limit=120)
def extract_document(attachment_id: int) -> str | None:
    with session_scope() as session:
        attachment = session.get(Attachment, attachment_id)
        if attachment is None:
            return None
        total = extract_attachment(session, attachment)
        return str(total) if total is not None else None
