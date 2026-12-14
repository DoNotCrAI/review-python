"""Per-tenant overrides of business settings (SPEC §23).

Tenant admins may tune a few thresholds for their book. Overrides are layered on top of the
global settings and cached per process.
"""
from __future__ import annotations

from decimal import Decimal
from functools import lru_cache
from typing import Any, Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import Settings, get_settings
from ..core.errors import Conflict
from ..db.session import SessionLocal
from ..models.tenant_setting import TenantSetting
from . import audit

PARSERS: dict[str, Callable[[str], Any]] = {
    "auto_approve_limit": Decimal,
    "second_approval_threshold": Decimal,
    "fraud_review_threshold": float,
    "default_page_size": int,
    "payment_provider_url": str,
    "mail_from": str,
    # Free text, not a Settings field: read directly by services/subrogation.py.
    "demand_letter_template": str,
}

NOT_SETTINGS = frozenset({"demand_letter_template"})


def parse(key: str, raw: str) -> Any:
    try:
        parser = PARSERS[key]
    except KeyError as exc:
        raise Conflict(f"setting {key} cannot be overridden") from exc
    try:
        return parser(raw)
    except (ValueError, ArithmeticError) as exc:
        raise Conflict(f"invalid value for {key}") from exc


def overrides_for(session: Session, tenant_id: int) -> dict[str, Any]:
    rows = session.scalars(select(TenantSetting).where(TenantSetting.tenant_id == tenant_id))
    return {row.key: parse(row.key, row.value) for row in rows}


@lru_cache(maxsize=None)
def effective_settings(tenant_id: int) -> Settings:
    base = get_settings()
    with SessionLocal() as session:
        overrides = overrides_for(session, tenant_id)
    return base.model_copy(update={k: v for k, v in overrides.items() if k not in NOT_SETTINGS})


def set_override(session: Session, tenant_id: int, key: str, raw: str, actor: str) -> TenantSetting:
    parse(key, raw)
    row = session.scalars(
        select(TenantSetting).where(TenantSetting.tenant_id == tenant_id, TenantSetting.key == key)
    ).first()
    old = row.value if row else None
    if row is None:
        row = TenantSetting(tenant_id=tenant_id, key=key, value=raw, updated_by=actor)
        session.add(row)
    else:
        row.value = raw
        row.updated_by = actor
    audit.record(
        session,
        tenant_id=tenant_id,
        entity="tenant_setting",
        entity_id=tenant_id,
        action="setting_changed",
        actor=actor,
        payload={"key": key, "from": old, "to": raw},
    )
    session.commit()
    effective_settings.cache_clear()
    return row
