from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from claims_engine.core.errors import Forbidden, NotFound
from claims_engine.services import impersonation


def _session(user: object) -> MagicMock:
    session = MagicMock()
    session.scalars.return_value.first.return_value = user
    return session


def test_unknown_user() -> None:
    with pytest.raises(NotFound):
        impersonation.impersonation_token(_session(None), "x@example.com", "sam", "ticket SUP-1234 repro")


def test_sensitive_roles_are_dropped() -> None:
    user = MagicMock(id=7, tenant_id=3, roles=["adjuster", "finance"])
    with patch.object(impersonation, "create_access_token", return_value="tok") as create:
        _, token = impersonation.impersonation_token(_session(user), "a@example.com", "sam", "ticket SUP-1234 repro")
    assert token == "tok"
    create.assert_called_once_with("7", 3, ["adjuster"])


def test_only_sensitive_roles() -> None:
    user = MagicMock(id=7, tenant_id=3, roles=["finance"])
    with pytest.raises(Forbidden):
        impersonation.impersonation_token(_session(user), "a@example.com", "sam", "ticket SUP-1234 repro")
