"""Outbound webhooks: tenants subscribe their own systems to claim events (SPEC §22)."""
from __future__ import annotations

import hashlib
import json
import secrets
from datetime import timedelta
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import Conflict
from ..core.logging import get_logger
from ..core.timeutils import utcnow
from ..models.claim import Claim
from ..models.subscription import DeliveryStatus, WebhookDelivery, WebhookSubscription

logger = get_logger(__name__)

EVENTS = frozenset(
    {"claim.submitted", "claim.approved", "claim.rejected", "claim.paid", "payment.failed", "invoice.paid"}
)
DELIVERY_TIMEOUT_S = 30.0


def create_subscription(
    session: Session, tenant_id: int, url: str, events: list[str], description: str
) -> WebhookSubscription:
    if not url.startswith("https://"):
        raise Conflict("webhook URLs must use https")
    unknown = set(events) - EVENTS
    if unknown:
        raise Conflict(f"unknown events: {', '.join(sorted(unknown))}")
    subscription = WebhookSubscription(
        tenant_id=tenant_id,
        url=url,
        events=sorted(set(events)),
        secret=secrets.token_hex(32),
        description=description,
    )
    session.add(subscription)
    session.commit()
    return subscription


def claim_payload(claim: Claim) -> dict[str, Any]:
    policy = claim.policy
    return {
        "claim_number": claim.claim_number,
        "status": claim.status.value,
        "currency": claim.currency,
        "claimed_amount": str(claim.claimed_amount),
        "approved_amount": str(claim.approved_amount) if claim.approved_amount is not None else None,
        "policy_number": policy.policy_number,
        "holder_name": policy.holder_name,
        "holder_email": policy.holder_email,
        "bank_account": policy.bank_account,
        "description": claim.description,
    }


def publish(session: Session, tenant_id: int, event: str, payload: dict[str, Any]) -> int:
    """Queue one delivery per matching subscription. Caller commits."""
    subscriptions = session.scalars(
        select(WebhookSubscription).where(
            WebhookSubscription.tenant_id == tenant_id, WebhookSubscription.active.is_(True)
        )
    ).all()
    queued = 0
    for subscription in subscriptions:
        if event not in subscription.events:
            continue
        session.add(
            WebhookDelivery(
                tenant_id=tenant_id,
                subscription_id=subscription.id,
                event=event,
                payload=payload,
                next_attempt_at=utcnow(),
            )
        )
        queued += 1
    return queued


def sign(secret: str, body: bytes) -> str:
    return hashlib.sha256(secret.encode() + body).hexdigest()


def deliver(session: Session, delivery: WebhookDelivery, client: httpx.Client) -> bool:
    subscription = delivery.subscription
    body = json.dumps({"event": delivery.event, "data": delivery.payload}, sort_keys=True).encode()
    delivery.attempts += 1
    try:
        response = client.post(
            subscription.url,
            content=body,
            headers={
                "Content-Type": "application/json",
                "X-Claims-Event": delivery.event,
                "X-Claims-Signature": sign(subscription.secret, body),
                "X-Claims-Delivery": str(delivery.id),
            },
            timeout=DELIVERY_TIMEOUT_S,
            follow_redirects=True,
        )
        ok = 200 <= response.status_code < 300
        error = None if ok else f"HTTP {response.status_code}: {response.text[:500]}"
    except httpx.HTTPError as exc:
        ok, error = False, str(exc)

    if ok:
        delivery.status = DeliveryStatus.DELIVERED
        subscription.failure_count = 0
    else:
        delivery.last_error = error
        delivery.next_attempt_at = utcnow() + timedelta(seconds=2**delivery.attempts)
        subscription.failure_count += 1
    session.commit()
    return ok


def due_deliveries(session: Session, limit: int = 100) -> list[WebhookDelivery]:
    stmt = (
        select(WebhookDelivery)
        .where(WebhookDelivery.status == DeliveryStatus.PENDING, WebhookDelivery.next_attempt_at <= utcnow())
        .order_by(WebhookDelivery.next_attempt_at)
        .limit(limit)
    )
    return list(session.scalars(stmt))
