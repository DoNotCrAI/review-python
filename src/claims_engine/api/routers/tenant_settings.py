"""Tenant setting overrides (SPEC §23)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ...services import tenant_config
from ...services.claim_service import Actor
from ..deps import get_db, require_role

router = APIRouter(prefix="/tenant-settings", tags=["tenant"])


class SettingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str = Field(min_length=1, max_length=2048)


@router.get("")
def list_settings(
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return {k: str(v) for k, v in tenant_config.overrides_for(db, actor.tenant_id).items()}


@router.put("/{key}")
def put_setting(
    key: str,
    body: SettingIn,
    actor: Actor = Depends(require_role("tenant_admin")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    row = tenant_config.set_override(db, actor.tenant_id, key, body.value, actor.label)
    return {"key": row.key, "value": row.value}
