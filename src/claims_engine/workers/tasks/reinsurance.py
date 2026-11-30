from __future__ import annotations

from sqlalchemy import select

from ...db.session import session_scope
from ...models.tenant import Tenant
from ...services.reinsurance import cede_new_payments
from ..celery_app import celery_app


@celery_app.task(name="claims.cede_payments", acks_late=True, autoretry_for=(Exception,), max_retries=3)
def cede_payments() -> int:
    total = 0
    with session_scope() as session:
        for tenant_id in session.scalars(select(Tenant.id)).all():
            total += cede_new_payments(session, tenant_id)
    return total
