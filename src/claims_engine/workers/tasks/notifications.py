from __future__ import annotations

from ...core.cache import get_redis
from ...db.session import session_scope
from ...models.claim import Claim
from ...services.notifications import notify_claim_status
from ..celery_app import celery_app


@celery_app.task(name="claims.notify_status", acks_late=True)
def notify_status(claim_id: int, event: str) -> int:
    """Send a status email once per (claim, event). Safe to redeliver."""
    marker = f"notified:{claim_id}:{event}"
    if not get_redis().set(marker, "1", nx=True, ex=7 * 24 * 3600):
        return 0
    with session_scope() as session:
        claim = session.get(Claim, claim_id)
        if claim is None:
            return 0
        return notify_claim_status(claim, claim.policy, event)
