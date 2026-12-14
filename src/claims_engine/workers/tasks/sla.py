from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.logging import get_logger
from ...core.timeutils import utcnow
from ...db.session import session_scope
from ...integrations.email import send_email
from ...models.holiday import TenantHoliday
from ...models.tenant import Tenant
from ...models.user import User
from ...services.sla import open_claims, sla_for_claim
from ..celery_app import celery_app

logger = get_logger(__name__)


def _supervisors(session: Session, tenant_id: int) -> list[str]:
    users = session.scalars(select(User).where(User.tenant_id == tenant_id, User.is_active.is_(True)))
    return [u.email for u in users if "claims_supervisor" in (u.roles or [])]


@celery_app.task(name="claims.check_sla")
def check_sla() -> int:
    now = utcnow()
    escalated = 0
    with session_scope() as session:
        for tenant in session.scalars(select(Tenant)).all():
            holidays = {
                h.day
                for h in session.scalars(select(TenantHoliday).where(TenantHoliday.tenant_id == tenant.id))
            }
            supervisors = _supervisors(session, tenant.id)
            for claim in open_claims(session, tenant.id):
                status = sla_for_claim(session, claim, tenant.timezone, holidays)
                breaches = status.breached(now)
                if not breaches:
                    continue
                escalated += 1
                for address in supervisors:
                    send_email(
                        to=address,
                        subject=f"SLA breached on claim {claim.claim_number}",
                        body=_body(claim.claim_number, breaches, status.first_response_due, status.decision_due),
                    )
    logger.info("sla_checked", extra={"escalated": escalated})
    return escalated


def _body(number: str, breaches: list[str], first_due: datetime, decision_due: datetime) -> str:
    return (
        f"Claim {number} breached: {', '.join(breaches)}.\n"
        f"First response was due {first_due.isoformat()}; decision due {decision_due.isoformat()}.\n"
    )
