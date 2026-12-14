from __future__ import annotations

from datetime import date
from decimal import Decimal
from xml.etree import ElementTree

from claims_engine.models.payment import Payment
from claims_engine.models.policy import Policy
from claims_engine.models.tenant import Tenant
from claims_engine.services.sepa import build_batch

NS = {"p": "urn:iso:std:iso:20022:tech:xsd:pain.001.001.03"}


def _rows() -> list[tuple[Payment, Policy]]:
    p1 = Payment(amount=Decimal("100.10"), currency="EUR", idempotency_key="claim-1")
    p2 = Payment(amount=Decimal("200.20"), currency="EUR", idempotency_key="claim-2")
    pol1 = Policy(holder_name="Anna Jansen", bank_account="NL91ABNA0417164300")
    pol2 = Policy(holder_name="Luca Rossi", bank_account="IT60X0542811101000000123456")
    return [(p1, pol1), (p2, pol2)]


def test_batch_is_valid_xml_with_totals() -> None:
    batch = build_batch(Tenant(slug="acme", name="Acme Insurance"), "DE89370400440532013000", date(2026, 1, 30), _rows())
    root = ElementTree.fromstring(batch.xml.encode())
    assert root.find(".//p:GrpHdr/p:NbOfTxs", NS).text == "2"
    assert root.find(".//p:GrpHdr/p:CtrlSum", NS).text == "300.30"
    assert batch.total == Decimal("300.30")
    names = [n.text for n in root.findall(".//p:Cdtr/p:Nm", NS)]
    assert names == ["Anna Jansen", "Luca Rossi"]


def test_message_id() -> None:
    batch = build_batch(Tenant(slug="acme", name="Acme"), "DE89370400440532013000", date(2026, 1, 30), [])
    assert batch.message_id == "ACME-20260130"
    assert batch.count == 0
