from __future__ import annotations

import httpx

from ...core.logging import get_logger
from ...db.session import session_scope
from ...services.outbound import deliver, due_deliveries
from ..celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(name="claims.deliver_webhooks")
def deliver_webhooks() -> int:
    delivered = 0
    with session_scope() as session, httpx.Client() as client:
        for delivery in due_deliveries(session):
            if deliver(session, delivery, client):
                delivered += 1
    logger.info("webhooks_delivered", extra={"delivered": delivered})
    return delivered
