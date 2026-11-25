from __future__ import annotations

from sqlalchemy import select

from ...core.logging import get_logger
from ...db.session import session_scope
from ...models.tenant import Tenant
from ...services.reserve_service import release_reserves_for_payments
from ..celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(name="claims.release_reserves", acks_late=True)
def release_reserves() -> int:
    total = 0
    with session_scope() as session:
        tenant_ids = session.scalars(select(Tenant.id)).all()
    for tenant_id in tenant_ids:
        with session_scope() as session:
            changed = release_reserves_for_payments(session, tenant_id)
        logger.info("reserves_released", extra={"tenant_id": tenant_id, "claims": changed})
        total += changed
    return total
