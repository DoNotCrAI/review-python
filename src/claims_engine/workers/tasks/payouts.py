from __future__ import annotations

from ...core.logging import get_logger
from ...db.session import session_scope
from ...integrations.payment_provider import default_client
from ...repositories.payments import PaymentRepository
from ...services.payout_service import PayoutService
from ...services.tenant_config import effective_settings
from ..celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(
    name="claims.send_payment",
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    max_retries=8,
    acks_late=True,
)
def send_payment(self, payment_id: int) -> str:  # type: ignore[no-untyped-def]
    with session_scope() as session:
        payment = PaymentRepository(session).get(payment_id)
        tenant_settings = effective_settings(payment.tenant_id) if payment else None
    provider = default_client(tenant_settings)
    try:
        with session_scope() as session:
            payment = PayoutService(session, provider).send_payment(payment_id)
            return payment.status.value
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
