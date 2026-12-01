from __future__ import annotations

from decimal import Decimal

import pytest

from claims_engine.core.errors import Conflict
from claims_engine.services.tenant_config import parse


def test_parse_money() -> None:
    assert parse("auto_approve_limit", "4000.00") == Decimal("4000.00")


def test_parse_float() -> None:
    assert parse("fraud_review_threshold", "0.75") == 0.75


def test_unknown_key_rejected() -> None:
    with pytest.raises(Conflict):
        parse("jwt_secret", "x")


def test_invalid_value_rejected() -> None:
    with pytest.raises(Conflict):
        parse("default_page_size", "lots")
