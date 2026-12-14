"""Premium billing endpoints and the payment-provider collections webhook (SPEC §14)."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ...core.errors import NotFound
from ...core.security import sign_payload, signatures_match
from ...models.tenant import Tenant
from ...repositories.billing import BillingRepository
from ...repositories.policies import PolicyRepository
from ...schemas.billing import CancellationIn, CancellationOut, CollectionEvent, PremiumInvoiceOut
from ...services import billing_service
from ...services.claim_service import Actor
from ..deps import get_current_actor, get_db, require_role

router = APIRouter(tags=["billing"])


@router.post("/policies/{policy_id}/premium-schedule", response_model=list[PremiumInvoiceOut])
def create_schedule(
    policy_id: int,
    actor: Actor = Depends(require_role("underwriter")),
    db: Session = Depends(get_db),
) -> list[PremiumInvoiceOut]:
    policy = PolicyRepository(db).get(actor.tenant_id, policy_id)
    if policy is None:
        raise NotFound(f"policy {policy_id} not found")
    return [PremiumInvoiceOut.model_validate(i) for i in billing_service.create_schedule(db, policy, actor.label)]


@router.get("/policies/{policy_id}/premium-invoices", response_model=list[PremiumInvoiceOut])
def premium_invoices(
    policy_id: int,
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> list[PremiumInvoiceOut]:
    return [
        PremiumInvoiceOut.model_validate(i)
        for i in BillingRepository(db).invoices_for_policy(actor.tenant_id, policy_id)
    ]


@router.post("/policies/{policy_id}/cancel", response_model=CancellationOut)
def cancel(
    policy_id: int,
    body: CancellationIn,
    actor: Actor = Depends(require_role("underwriter")),
    db: Session = Depends(get_db),
) -> CancellationOut:
    refund = billing_service.cancel_policy(
        db, actor.tenant_id, policy_id, body.cancel_on, by_insurer=body.by_insurer, actor=actor.label
    )
    return CancellationOut(policy_id=policy_id, cancel_on=body.cancel_on, refund=refund)


@router.post("/webhooks/payments/collections", status_code=status.HTTP_202_ACCEPTED)
async def collection_webhook(
    request: Request,
    x_provider_signature: str = Header(default=""),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    raw = await request.body()
    secret = get_settings().payment_provider_key.get_secret_value()
    if not x_provider_signature or not signatures_match(x_provider_signature, sign_payload(raw, secret)):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad signature")

    event = CollectionEvent.model_validate_json(raw)
    if event.type != "collection.succeeded":
        return {"status": "ignored"}

    tenant = db.scalars(select(Tenant).where(Tenant.slug == event.tenant_slug)).first()
    if tenant is None:
        raise NotFound(f"tenant {event.tenant_slug} not found")

    billing_service.apply_collection(
        db,
        tenant_id=tenant.id,
        policy_number=event.policy_number,
        provider_event_id=event.id,
        amount=Decimal(event.amount_minor) / 100,
        currency=event.currency,
        received_at=datetime.fromtimestamp(event.created, tz=timezone.utc),
    )
    return {"status": "applied"}
