from __future__ import annotations

from datetime import timedelta

from ...core.logging import get_logger
from ...core.timeutils import utcnow
from ...db.session import session_scope
from ...fraud.rings import find_rings, load_links
from ...models.claim import Claim
from ..celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(name="claims.detect_fraud_rings")
def detect_fraud_rings(days: int = 365) -> int:
    with session_scope() as session:
        df = load_links(session.connection(), utcnow() - timedelta(days=days))
        rings = find_rings(df)
        for claim_id, reasons in rings.items():
            claim = session.get(Claim, claim_id)
            if claim is None:
                continue
            claim.fraud_flags = sorted(set(claim.fraud_flags or []) | set(reasons))
        logger.info("fraud_rings_detected", extra={"claims": len(rings)})
        return len(rings)
