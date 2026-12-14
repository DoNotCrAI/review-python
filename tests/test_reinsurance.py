from __future__ import annotations

from decimal import Decimal
from unittest.mock import MagicMock

from claims_engine.models.reinsurance import Treaty, TreatyKind
from claims_engine.services.reinsurance import ceded_for


def _payment(amount: str) -> MagicMock:
    return MagicMock(amount=Decimal(amount))


def test_quota_share() -> None:
    treaty = Treaty(kind=TreatyKind.QUOTA_SHARE, cession_pct=Decimal("30"))
    assert ceded_for(treaty, _payment("1000.00")) == Decimal("300.00")


def test_excess_of_loss_above_retention() -> None:
    treaty = Treaty(kind=TreatyKind.EXCESS_OF_LOSS, retention=Decimal("50000"), layer_limit=Decimal("200000"))
    assert ceded_for(treaty, _payment("80000.00")) == Decimal("30000.00")


def test_excess_of_loss_below_retention() -> None:
    treaty = Treaty(kind=TreatyKind.EXCESS_OF_LOSS, retention=Decimal("50000"), layer_limit=Decimal("200000"))
    assert ceded_for(treaty, _payment("20000.00")) == Decimal("0")
