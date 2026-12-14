from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from claims_engine.core.errors import Forbidden
from claims_engine.models.message import AuthorKind
from claims_engine.services import messaging
from claims_engine.services.claim_service import Actor

ADJUSTER = Actor(user_id=1, tenant_id=1, roles=("adjuster",))
HOLDER = Actor(user_id=2, tenant_id=1, roles=("policyholder",))


def _claim() -> MagicMock:
    claim = MagicMock()
    claim.id = 5
    claim.tenant_id = 1
    claim.claim_number = "CLM-0001-00000005"
    claim.policy.holder_name = "Ana"
    claim.policy.holder_email = "ana@example.com"
    return claim


def test_policyholder_cannot_write_internal_note() -> None:
    with pytest.raises(Forbidden):
        messaging.post_message(MagicMock(), HOLDER, _claim(), "hi", internal=True)


def test_staff_message_emails_policyholder() -> None:
    with patch.object(messaging, "send_email") as send:
        message = messaging.post_message(MagicMock(), ADJUSTER, _claim(), "We need a photo", internal=False)
    assert message.author_kind is AuthorKind.STAFF
    send.assert_called_once()
    assert send.call_args.kwargs["to"] == "ana@example.com"


def test_internal_note_is_not_emailed() -> None:
    with patch.object(messaging, "send_email") as send:
        messaging.post_message(MagicMock(), ADJUSTER, _claim(), "looks staged", internal=True)
    send.assert_not_called()


def test_template_renders_message() -> None:
    html = messaging.render_new_message(
        recipient_name="Ana", claim_number="CLM-1", claim_id=1, author_name="adj",
        body="Please upload the invoice", portal_url="https://portal",
    )
    assert "Please upload the invoice" in html
    assert "https://portal/claims/1/messages" in html
