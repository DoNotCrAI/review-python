"""SLA dashboard for claims supervisors (SPEC §18)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.timeutils import utcnow
from ...models.holiday import TenantHoliday
from ...models.tenant import Tenant
from ...services.claim_service import Actor
from ...services.sla import open_claims, sla_for_claim
from ..deps import get_db, require_role

router = APIRouter(prefix="/sla", tags=["sla"])


@router.get("/open-claims")
def open_claims_sla(
    actor: Actor = Depends(require_role("claims_supervisor")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    tenant = db.get(Tenant, actor.tenant_id)
    holidays = {
        h.day for h in db.scalars(select(TenantHoliday).where(TenantHoliday.tenant_id == actor.tenant_id))
    }
    now = utcnow()
    rows = []
    for claim in open_claims(db, actor.tenant_id):
        status = sla_for_claim(db, claim, tenant.timezone if tenant else "UTC", holidays)
        rows.append(
            {
                "claim_number": status.claim_number,
                "first_response_due": status.first_response_due,
                "first_response_at": status.first_response_at,
                "decision_due": status.decision_due,
                "breaches": status.breached(now),
            }
        )
    return sorted(rows, key=lambda r: r["decision_due"])
