from __future__ import annotations

from datetime import date, timedelta

from ...db.session import session_scope
from ...services.reconciliation import fetch_statement, reconcile
from ..celery_app import celery_app


@celery_app.task(name="claims.reconcile_statement", autoretry_for=(Exception,), max_retries=6, retry_backoff=True)
def reconcile_statement(day: str | None = None) -> int:
    statement_day = date.fromisoformat(day) if day else date.today() - timedelta(days=1)
    data = fetch_statement(statement_day)
    with session_scope() as session:
        return reconcile(session, data, statement_day, "provider", "system:reconciliation").matched
