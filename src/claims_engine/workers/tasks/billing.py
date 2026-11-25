from __future__ import annotations

from ...core.logging import get_logger
from ...db.session import session_scope
from ...services.billing_service import run_dunning
from ..celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(name="claims.run_dunning")
def dunning() -> int:
    with session_scope() as session:
        return run_dunning(session)
