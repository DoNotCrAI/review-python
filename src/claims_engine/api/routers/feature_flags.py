"""Feature flags (SPEC §36)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models.feature_flag import FeatureFlag
from ...services import feature_flags
from ...services.claim_service import Actor
from ..deps import get_db, require_role

router = APIRouter(prefix="/feature-flags", tags=["feature-flags"])


class FlagIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    rollout_pct: int = Field(ge=0, le=100)


@router.get("")
def list_flags(
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return [
        {"name": f.name, "enabled": f.enabled, "rollout_pct": f.rollout_pct,
         "active_for_you": feature_flags.is_enabled(db, f.name, actor.tenant_id)}
        for f in db.scalars(select(FeatureFlag).order_by(FeatureFlag.name))
    ]


@router.put("/{name}")
def set_flag(
    name: str,
    body: FlagIn,
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    row = feature_flags.set_flag(
        db, name, enabled=body.enabled, rollout_pct=body.rollout_pct, actor=actor.label, tenant_id=actor.tenant_id
    )
    return {"name": row.name, "enabled": row.enabled, "rollout_pct": row.rollout_pct}
