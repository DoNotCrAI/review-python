"""Mobile API v2 (SPEC 11.4): cursor pagination and a flatter claim shape for the apps."""
from __future__ import annotations

import base64
import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ...models.claim import Claim, ClaimStatus
from ...services.claim_access import is_staff
from ...services.claim_service import Actor
from ...models.user import User
from ...models.policy import Policy
from ..deps import get_current_actor, get_db

router = APIRouter(prefix="/v2", tags=["mobile-v2"])


def encode_cursor(tenant_id: int, last_id: int) -> str:
    return base64.urlsafe_b64encode(json.dumps({"t": tenant_id, "id": last_id}).encode()).decode()


def decode_cursor(cursor: str) -> tuple[int, int]:
    try:
        data = json.loads(base64.urlsafe_b64decode(cursor.encode()))
        return int(data["t"]), int(data["id"])
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid cursor") from exc


def claim_v2(claim: Claim) -> dict[str, Any]:
    return {
        "id": claim.id,
        "number": claim.claim_number,
        "status": claim.status.value,
        "incident_date": claim.incident_date.isoformat(),
        "currency": claim.currency,
        "claimed": float(claim.claimed_amount),
        "approved": float(claim.approved_amount) if claim.approved_amount is not None else None,
        "paid": float(sum((p.amount for p in claim.payments), start=0)),
        "policy": claim.policy.policy_number,
    }


@router.get("/claims")
def list_claims(
    cursor: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    status_filter: ClaimStatus | None = Query(default=None, alias="status"),
    actor: Actor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tenant_id, after_id = decode_cursor(cursor) if cursor else (actor.tenant_id, 0)
    stmt = (
        select(Claim)
        .where(Claim.tenant_id == tenant_id, Claim.id > after_id)
        .options(selectinload(Claim.payments), selectinload(Claim.policy))
        .order_by(Claim.id)
        .limit(limit)
    )
    if status_filter is not None:
        stmt = stmt.where(Claim.status == status_filter)
    if not is_staff(actor):
        user = db.get(User, actor.user_id)
        stmt = stmt.join(Policy, Policy.id == Claim.policy_id).where(Policy.holder_email == (user.email if user else ""))
    claims = list(db.scalars(stmt))
    next_cursor = encode_cursor(tenant_id, claims[-1].id) if len(claims) == limit else None
    return {"items": [claim_v2(c) for c in claims], "next_cursor": next_cursor}
