from __future__ import annotations

from unittest.mock import patch

from claims_engine.services.notifications import notify_claim_status

from .conftest import make_claim, make_policy


def test_notifies_policyholder(tenant) -> None:
    policy = make_policy(tenant)
    claim = make_claim(tenant, policy)
    with patch("claims_engine.services.notifications.send_email") as send:
        sent = notify_claim_status(claim, policy, "approved")
    assert sent == 1
    assert send.call_args.kwargs["to"] == policy.holder_email


def test_email_failure_does_not_raise(tenant) -> None:
    policy = make_policy(tenant)
    claim = make_claim(tenant, policy)
    with patch("claims_engine.services.notifications.send_email", side_effect=OSError("smtp down")):
        assert notify_claim_status(claim, policy, "approved", ["ops@example.com"]) == 0
