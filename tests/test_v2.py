from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi import HTTPException

from claims_engine.api.routers.v2 import claim_v2, decode_cursor, encode_cursor

from .conftest import make_claim


def test_cursor_round_trip() -> None:
    assert decode_cursor(encode_cursor(3, 1200)) == (3, 1200)


def test_invalid_cursor() -> None:
    with pytest.raises(HTTPException):
        decode_cursor("not-a-cursor")


def test_claim_shape(tenant, policy) -> None:
    claim = make_claim(tenant, policy, approved_amount=Decimal("1000.10"))
    claim.payments = []
    out = claim_v2(claim)
    assert out["number"] == "CLM-0001-00000001"
    assert out["approved"] == 1000.1
    assert out["paid"] == 0
