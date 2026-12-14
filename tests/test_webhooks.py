from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from claims_engine.models import ClaimStatus
from claims_engine.services import partner_service
from claims_engine.services.partner_service import PartnerEvent, apply_partner_event

from .conftest import make_claim


@pytest.fixture(autouse=True)
def reset_dedupe():
    partner_service._processed_events.clear()
    yield
    partner_service._processed_events.clear()


def event(**overrides) -> PartnerEvent:
    values = dict(
        event_id="evt_00000001",
        claim_number="CLM-0001-00000001",
        status=ClaimStatus.UNDER_REVIEW,
        note="repair estimate received",
        partner="fixit-network",
    )
    values.update(overrides)
    return PartnerEvent(**values)


def test_partner_moves_claim_to_review(session, tenant, policy) -> None:
    claim = make_claim(tenant, policy)
    session.add(claim)
    session.flush()
    assert apply_partner_event(session, tenant, event()) == "applied"
    assert claim.status is ClaimStatus.UNDER_REVIEW


def test_duplicate_event_ignored(session, tenant, policy) -> None:
    claim = make_claim(tenant, policy)
    session.add(claim)
    session.flush()
    apply_partner_event(session, tenant, event())
    assert apply_partner_event(session, tenant, event()) == "duplicate"


def test_webhook_endpoint_accepts_signed_event() -> None:
    from claims_engine.api.routers import webhooks

    db = MagicMock()
    db.scalars.return_value.first.return_value = MagicMock(webhook_secret="s3cret")
    request = MagicMock()

    async def body():
        return event().model_dump(mode="json")

    request.json = body
    with (
        patch.object(webhooks, "verify_signature", return_value=True),
        patch.object(webhooks.partner_service, "apply_partner_event", return_value="applied"),
    ):
        import asyncio

        result = asyncio.run(webhooks.partner_event("acme", request, "sig", db))
    assert result == {"result": "applied"}
