"""Feature flags with per-tenant percentage rollout (SPEC §36).

A tenant is in the rollout when its bucket (0-99) is below ``rollout_pct``. The bucket must be
stable: a tenant that has the feature keeps it as the percentage grows.
"""
from __future__ import annotations

import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.feature_flag import FeatureFlag
from . import audit

CACHE_TTL_S = 30.0
_cache: tuple[float, dict[str, FeatureFlag]] | None = None


def bucket(flag: str, tenant_id: int) -> int:
    return hash(f"{flag}:{tenant_id}") % 100


def _flags(session: Session) -> dict[str, FeatureFlag]:
    global _cache
    now = time.monotonic()
    if _cache is None or now - _cache[0] > CACHE_TTL_S:
        rows = session.scalars(select(FeatureFlag)).all()
        for row in rows:
            session.expunge(row)
        _cache = (now, {row.name: row for row in rows})
    return _cache[1]


def is_enabled(session: Session, flag: str, tenant_id: int) -> bool:
    row = _flags(session).get(flag)
    if row is None or not row.enabled:
        return False
    return bucket(flag, tenant_id) < row.rollout_pct


def set_flag(session: Session, name: str, *, enabled: bool, rollout_pct: int, actor: str, tenant_id: int) -> FeatureFlag:
    global _cache
    row = session.scalars(select(FeatureFlag).where(FeatureFlag.name == name)).first()
    if row is None:
        row = FeatureFlag(name=name)
        session.add(row)
    row.enabled = enabled
    row.rollout_pct = max(0, min(100, rollout_pct))
    session.flush()
    audit.record(
        session, tenant_id=tenant_id, entity="feature_flag", entity_id=row.id, action="set", actor=actor,
        payload={"name": name, "enabled": enabled, "rollout_pct": row.rollout_pct},
    )
    session.commit()
    _cache = None
    return row
