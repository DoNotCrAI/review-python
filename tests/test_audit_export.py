from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from unittest.mock import MagicMock

from claims_engine.services.audit_export import COLUMNS, csv_rows


def _event(event_id: int, payload: dict) -> MagicMock:
    event = MagicMock()
    event.id = event_id
    event.created_at = datetime(2025, 11, 1, 12, 0, tzinfo=timezone.utc)
    event.entity = "claim"
    event.entity_id = 7
    event.action = "approved"
    event.actor = "user:3"
    event.payload = payload
    return event


def test_csv_has_header_and_rows() -> None:
    text = "".join(csv_rows(iter([_event(1, {"reason": "ok"}), _event(2, {})])))
    rows = list(csv.reader(io.StringIO(text)))
    assert tuple(rows[0]) == COLUMNS
    assert rows[1][0] == "1"
    assert rows[1][6] == '{"reason": "ok"}'
    assert len(rows) == 3
