from __future__ import annotations

from ...db.session import session_scope
from ...services.scheduled_reports import run_due
from ..celery_app import celery_app


@celery_app.task(name="claims.run_scheduled_reports")
def run_scheduled_reports() -> int:
    with session_scope() as session:
        return run_due(session)
