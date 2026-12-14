from __future__ import annotations

from ...db.session import session_scope
from ...services.surveys import create_invites
from ..celery_app import celery_app


@celery_app.task(name="claims.send_survey_invites")
def send_survey_invites() -> int:
    with session_scope() as session:
        return create_invites(session)
