"""Salvage of total-loss items (SPEC §34)."""
from __future__ import annotations

import re
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import Conflict, NotFound
from ..core.money import percent_of, quantize_money
from ..core.timeutils import utcnow
from ..models.claim import Claim
from ..models.reserve import RecoveryKind
from ..models.salvage import SalvageItem, SalvageStatus
from ..schemas.reserve import RecoveryIn
from . import audit
from .reserve_service import receive_recovery, register_recovery

VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")


def list_item(
    session: Session,
    tenant_id: int,
    claim_id: int,
    *,
    description: str,
    vin: str | None,
    estimated_value: Decimal,
    auction_fee_pct: Decimal,
    actor: str,
) -> SalvageItem:
    claim = session.get(Claim, claim_id)
    if claim is None or claim.tenant_id != tenant_id:
        raise NotFound(f"claim {claim_id} not found")
    if vin is not None and not VIN_RE.match(vin.upper()):
        raise Conflict("invalid VIN")
    item = SalvageItem(
        tenant_id=tenant_id,
        claim_id=claim.id,
        description=description,
        vin=vin.upper() if vin else None,
        currency=claim.currency,
        estimated_value=estimated_value,
        auction_fee_pct=auction_fee_pct,
    )
    session.add(item)
    session.flush()
    audit.record(
        session, tenant_id=tenant_id, entity="claim", entity_id=claim.id, action="salvage_listed",
        actor=actor, payload={"salvage_id": item.id, "estimated": str(estimated_value)},
    )
    session.commit()
    return item


def net_proceeds(item: SalvageItem, sale_price: Decimal) -> Decimal:
    fee = percent_of(item.estimated_value, item.auction_fee_pct)
    return quantize_money(sale_price - fee)


def record_sale(
    session: Session, tenant_id: int, item_id: int, *, sale_price: Decimal, buyer: str, actor: str
) -> SalvageItem:
    item = _item(session, tenant_id, item_id)
    if item.status is SalvageStatus.RETAINED:
        raise Conflict("item was retained by the policyholder")
    item.sale_price = sale_price
    item.buyer = buyer
    item.sold_at = utcnow()
    item.status = SalvageStatus.SOLD
    net = net_proceeds(item, sale_price)
    recovery = register_recovery(
        session,
        tenant_id,
        item.claim_id,
        RecoveryIn(
            kind=RecoveryKind.SALVAGE,
            counterparty=buyer,
            currency=item.currency,
            expected_amount=net,
            notes=f"salvage {item.id}",
        ),
        actor,
    )
    receive_recovery(session, tenant_id, recovery.id, net, actor)
    return item


def retain(session: Session, tenant_id: int, item_id: int, actor: str) -> Decimal:
    """The policyholder keeps the item; the salvage value is deducted from the next payout."""
    item = _item(session, tenant_id, item_id)
    if item.status is not SalvageStatus.LISTED:
        raise Conflict(f"item is {item.status.value}")
    claim = session.get(Claim, item.claim_id)
    item.status = SalvageStatus.RETAINED
    base = claim.approved_amount or claim.claimed_amount
    claim.approved_amount = quantize_money(base - item.estimated_value)
    audit.record(
        session, tenant_id=tenant_id, entity="claim", entity_id=claim.id, action="salvage_retained",
        actor=actor, payload={"salvage_id": item.id, "deducted": str(item.estimated_value)},
    )
    session.commit()
    return claim.approved_amount


def open_items(session: Session, tenant_id: int) -> list[SalvageItem]:
    return list(
        session.scalars(
            select(SalvageItem).where(SalvageItem.tenant_id == tenant_id, SalvageItem.status == SalvageStatus.LISTED)
        )
    )


def _item(session: Session, tenant_id: int, item_id: int) -> SalvageItem:
    item = session.get(SalvageItem, item_id)
    if item is None or item.tenant_id != tenant_id:
        raise NotFound(f"salvage item {item_id} not found")
    return item
