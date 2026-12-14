from __future__ import annotations

from datetime import date
from decimal import Decimal
import json

from claims_engine.models.claim import ClaimStatus
from claims_engine.services.privacy import _json_default, pseudonym


def test_pseudonym_is_stable_and_case_insensitive() -> None:
    assert pseudonym("Ana@Example.com") == pseudonym("ana@example.com")
    assert pseudonym("ana@example.com").startswith("erased-")


def test_pseudonym_differs_per_subject() -> None:
    assert pseudonym("a@example.com") != pseudonym("b@example.com")


def test_export_json_encoding() -> None:
    payload = {"amount": Decimal("10.50"), "day": date(2025, 1, 2), "status": ClaimStatus.PAID}
    assert json.loads(json.dumps(payload, default=_json_default)) == {
        "amount": "10.50",
        "day": "2025-01-02",
        "status": "paid",
    }
