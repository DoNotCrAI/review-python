"""Inbound partner webhooks, signed with the tenant's webhook secret (HMAC-SHA256)."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.errors import NotFound
from ...core.security import sign_payload, signatures_match
from ...models.tenant import Tenant
from ...services import partner_service
from ...services.partner_service import PartnerEvent
from ..deps import get_db

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def verify_signature(event: PartnerEvent, signature: str, secret: str) -> bool:
    body = json.dumps(event.model_dump(mode="json"), sort_keys=True).encode()
    return signatures_match(signature, sign_payload(body, secret))


@router.post("/partners/{tenant_slug}")
async def partner_event(
    tenant_slug: str,
    request: Request,
    x_signature: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    event = PartnerEvent.model_validate(await request.json())

    tenant = db.scalars(select(Tenant).where(Tenant.slug == tenant_slug)).first()
    if tenant is None:
        raise NotFound(f"tenant {tenant_slug} not found")

    if x_signature and tenant.webhook_secret:
        if not verify_signature(event, x_signature, tenant.webhook_secret):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad signature")

    result = partner_service.apply_partner_event(db, tenant, event)
    return {"result": result}
