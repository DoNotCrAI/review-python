from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from ...integrations.payment_provider import default_client
from ...repositories.payments import PaymentRepository
from ...schemas.payment import PaymentOut
from ...services.claim_service import Actor
from ...services.payout_service import PayoutService
from ...workers.tasks.payouts import send_payment
from ..deps import get_current_actor, get_db, require_role

router = APIRouter(prefix="/claims/{claim_id}/payments", tags=["payments"])


@router.post("", response_model=PaymentOut, status_code=status.HTTP_202_ACCEPTED)
def create_payout(
    claim_id: int,
    actor: Actor = Depends(require_role("adjuster")),
    db: Session = Depends(get_db),
) -> PaymentOut:
    service = PayoutService(db, default_client())
    payment = service.create_payout(actor.tenant_id, claim_id, actor.label)
    db.commit()
    send_payment.delay(payment.id)
    return PaymentOut.model_validate(payment)


@router.get("", response_model=list[PaymentOut])
def list_payments(
    claim_id: int,
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> list[PaymentOut]:
    return [
        PaymentOut.model_validate(p)
        for p in PaymentRepository(db).list_for_claim(actor.tenant_id, claim_id)
    ]
