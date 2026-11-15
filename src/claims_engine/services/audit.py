from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from ..models.audit import AuditEvent


def record(
    session: Session,
    *,
    tenant_id: int,
    entity: str,
    entity_id: int,
    action: str,
    actor: str,
    payload: dict[str, Any] | None = None,
) -> AuditEvent:
    event = AuditEvent(
        tenant_id=tenant_id,
        entity=entity,
        entity_id=entity_id,
        action=action,
        actor=actor,
        payload=payload or {},
    )
    session.add(event)
    return event
