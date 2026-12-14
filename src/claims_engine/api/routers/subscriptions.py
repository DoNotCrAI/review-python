"""Outbound webhook subscriptions (SPEC §22): tenant admins only."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.errors import NotFound
from ...models.subscription import DeliveryStatus, WebhookDelivery, WebhookSubscription
from ...services import outbound
from ...services.claim_service import Actor
from ..deps import get_db, require_role

router = APIRouter(prefix="/webhook-subscriptions", tags=["webhooks"])


class SubscriptionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=10, max_length=2048)
    events: list[str] = Field(min_length=1, max_length=20)
    description: str = Field(default="", max_length=500)


class SubscriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    url: str
    events: list[str]
    secret: str
    active: bool
    failure_count: int
    description: str


class DeliveryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event: str
    status: DeliveryStatus
    attempts: int
    next_attempt_at: datetime
    last_error: str | None


@router.post("", response_model=SubscriptionOut, status_code=status.HTTP_201_CREATED)
def create(
    body: SubscriptionIn,
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> SubscriptionOut:
    return SubscriptionOut.model_validate(
        outbound.create_subscription(db, actor.tenant_id, body.url, body.events, body.description)
    )


@router.get("", response_model=list[SubscriptionOut])
def list_subscriptions(
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> list[SubscriptionOut]:
    subs = db.scalars(select(WebhookSubscription).where(WebhookSubscription.tenant_id == actor.tenant_id))
    return [SubscriptionOut.model_validate(s) for s in subs]


@router.get("/{subscription_id}/deliveries", response_model=list[DeliveryOut])
def deliveries(
    subscription_id: int,
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> list[DeliveryOut]:
    rows = db.scalars(
        select(WebhookDelivery)
        .where(WebhookDelivery.subscription_id == subscription_id)
        .order_by(WebhookDelivery.id.desc())
        .limit(200)
    )
    return [DeliveryOut.model_validate(d) for d in rows]


@router.delete("/{subscription_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(
    subscription_id: int,
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> None:
    sub = db.get(WebhookSubscription, subscription_id)
    if sub is None or sub.tenant_id != actor.tenant_id:
        raise NotFound(f"subscription {subscription_id} not found")
    sub.active = False
    db.commit()
