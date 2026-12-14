from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select

from ...db.session import session_scope
from ...models.tenant import Tenant
from ...services.fraud_service import score_claims
from ..celery_app import celery_app


@celery_app.task(name="claims.score_recent_claims")
def score_recent_claims(hours: int = 24) -> int:
    since = datetime.utcnow() - timedelta(hours=hours)
    total = 0
    with session_scope() as session:
        for tenant_id in session.scalars(select(Tenant.id)).all():
            total += score_claims(session, tenant_id, since)
    return total
