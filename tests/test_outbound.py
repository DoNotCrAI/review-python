from __future__ import annotations

import hashlib
from unittest.mock import MagicMock

import httpx
import pytest

from claims_engine.core.errors import Conflict
from claims_engine.models.subscription import DeliveryStatus, WebhookDelivery, WebhookSubscription
from claims_engine.services import outbound


def test_http_urls_rejected() -> None:
    with pytest.raises(Conflict):
        outbound.create_subscription(MagicMock(), 1, "http://example.com/hook", ["claim.approved"], "")


def test_unknown_event_rejected() -> None:
    with pytest.raises(Conflict):
        outbound.create_subscription(MagicMock(), 1, "https://example.com/hook", ["claim.exploded"], "")


def test_signature() -> None:
    assert outbound.sign("k", b"body") == hashlib.sha256(b"kbody").hexdigest()


def _delivery() -> WebhookDelivery:
    sub = WebhookSubscription(url="https://partner.example.com/hook", secret="k", events=["claim.approved"], failure_count=0)
    delivery = WebhookDelivery(id=1, event="claim.approved", payload={"claim_number": "C-1"}, attempts=0,
                               status=DeliveryStatus.PENDING)
    delivery.subscription = sub
    return delivery


def test_successful_delivery() -> None:
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(204)))
    delivery = _delivery()
    assert outbound.deliver(MagicMock(), delivery, client)
    assert delivery.status is DeliveryStatus.DELIVERED


def test_failed_delivery_is_rescheduled() -> None:
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(500, text="boom")))
    delivery = _delivery()
    assert not outbound.deliver(MagicMock(), delivery, client)
    assert delivery.status is DeliveryStatus.PENDING
    assert delivery.attempts == 1
    assert delivery.subscription.failure_count == 1
