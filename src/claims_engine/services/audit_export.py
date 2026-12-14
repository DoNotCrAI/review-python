"""Compliance export of the audit trail (SPEC §19).

Exports are streamed as CSV in pages so large tenants do not load millions of rows at once.
"""
from __future__ import annotations

import csv
import io
import json
from collections.abc import Iterator
from datetime import date, datetime, time, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.audit import AuditEvent

PAGE_SIZE = 5000
COLUMNS = ("id", "created_at", "entity", "entity_id", "action", "actor", "payload")


def _bounds(start: date, end: date) -> tuple[datetime, datetime]:
    return (
        datetime.combine(start, time.min, tzinfo=timezone.utc),
        datetime.combine(end, time.max, tzinfo=timezone.utc),
    )


def iter_events(
    session: Session, tenant_id: int, start: date, end: date, entity: str | None = None
) -> Iterator[AuditEvent]:
    lower, upper = _bounds(start, end)
    offset = 0
    while True:
        stmt = (
            select(AuditEvent)
            .where(
                AuditEvent.tenant_id == tenant_id,
                AuditEvent.created_at >= lower,
                AuditEvent.created_at <= upper,
            )
            .order_by(AuditEvent.created_at)
            .offset(offset)
            .limit(PAGE_SIZE)
        )
        if entity:
            stmt = stmt.where(AuditEvent.entity == entity)
        page = session.scalars(stmt).all()
        if not page:
            return
        yield from page
        offset += PAGE_SIZE


def csv_rows(events: Iterator[AuditEvent]) -> Iterator[str]:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(COLUMNS)
    yield buffer.getvalue()
    for event in events:
        buffer.seek(0)
        buffer.truncate(0)
        writer.writerow(
            [
                event.id,
                event.created_at.isoformat(),
                event.entity,
                event.entity_id,
                event.action,
                event.actor,
                json.dumps(event.payload, sort_keys=True),
            ]
        )
        yield buffer.getvalue()
