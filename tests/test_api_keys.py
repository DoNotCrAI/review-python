from __future__ import annotations

import hashlib

from claims_engine.core.api_keys import has_scope, new_key


def test_key_format() -> None:
    key, prefix, key_hash = new_key()
    assert key.startswith(f"ck_{prefix}_")
    assert key_hash == hashlib.sha256(key.encode()).hexdigest()


def test_keys_are_unique() -> None:
    assert new_key()[0] != new_key()[0]


def test_exact_scope() -> None:
    assert has_scope(("claims:read",), "claims:read")


def test_missing_scope() -> None:
    assert not has_scope(("policies:read",), "claims:read")
