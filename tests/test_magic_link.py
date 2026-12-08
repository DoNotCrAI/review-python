from __future__ import annotations

import pytest

from claims_engine.services import magic_link


def test_round_trip() -> None:
    token = magic_link.make_token(42, now=1_700_000_000)
    assert magic_link.read_token(token, now=1_700_000_100) == 42


def test_expired() -> None:
    token = magic_link.make_token(42, now=1_700_000_000)
    with pytest.raises(magic_link.MagicLinkError):
        magic_link.read_token(token, now=1_700_000_000 + magic_link.LINK_TTL_SECONDS + 1)


def test_tampered_user_id() -> None:
    token = magic_link.make_token(42, now=1_700_000_000)
    encoded, signature = token.rsplit(".", 1)
    forged = magic_link.make_token(43, now=1_700_000_000).rsplit(".", 1)[0]
    with pytest.raises(magic_link.MagicLinkError):
        magic_link.read_token(f"{forged}.{signature}", now=1_700_000_100)


def test_malformed() -> None:
    with pytest.raises(magic_link.MagicLinkError):
        magic_link.read_token("nonsense")
