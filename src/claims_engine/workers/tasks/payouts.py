from __future__ import annotations

from ...core.errors import TransientProviderError
from ...core.logging import get_logger
from ...db.session import session_scope
from ...integrations.payment_provider import default_client
from ...repositories.payments import PaymentRepository
from ...services.payout_service import PayoutService
from ..celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(
    name="claims.send_payment",
    bind=True,
    max_retries=5,
    default_retry_delay=30,
)
def send_payment(self, payment_id: int) -> str:  # type: ignore[no-untyped-def]
    provider = default_client()
    try:
        with session_scope() as session:
            payment = PayoutService(session, provider).send_payment(payment_id)
            return payment.status.value
    except TransientProviderError as exc:
        logger.warning("payment_transient_failure", payment_id=payment_id, error=str(exc))
        raise self.retry(exc=exc, countdown=30 * (2**self.request.retries))
    finally:
        provider.close()


@celery_app.task(name="claims.dispatch_pending_payments")
def dispatch_pending_payments() -> int:
    """Safety net: re-enqueue payments stuck in PENDING (e.g. the API crashed after commit)."""
    with session_scope() as session:
        ids = [p.id for p in PaymentRepository(session).pending(limit=500)]
    for payment_id in ids:
        send_payment.delay(payment_id)
    return len(ids)
