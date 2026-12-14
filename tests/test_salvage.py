from __future__ import annotations

from decimal import Decimal

import pytest

from claims_engine.core.errors import Conflict
from claims_engine.models.salvage import SalvageItem, SalvageStatus
from claims_engine.services import salvage

from .conftest import make_claim


def test_net_proceeds_deducts_fee() -> None:
    item = SalvageItem(estimated_value=Decimal("4000.00"), auction_fee_pct=Decimal("10.00"))
    assert salvage.net_proceeds(item, Decimal("4000.00")) == Decimal("3600.00")


def test_invalid_vin(session, tenant, policy) -> None:
    claim = make_claim(tenant, policy)
    session.add(claim)
    session.flush()
    with pytest.raises(Conflict):
        salvage.list_item(session, tenant.id, claim.id, description="Car", vin="IOQ123",
                          estimated_value=Decimal("1000"), auction_fee_pct=Decimal("10"), actor="user:1")


def test_retain_reduces_approved_amount(session, tenant, policy) -> None:
    claim = make_claim(tenant, policy, approved_amount=Decimal("9000.00"))
    session.add(claim)
    session.flush()
    item = salvage.list_item(session, tenant.id, claim.id, description="2019 hatchback", vin=None,
                             estimated_value=Decimal("1500.00"), auction_fee_pct=Decimal("10"), actor="user:1")
    assert salvage.retain(session, tenant.id, item.id, "user:1") == Decimal("7500.00")
    assert item.status is SalvageStatus.RETAINED
