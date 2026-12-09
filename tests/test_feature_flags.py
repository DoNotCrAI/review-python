from __future__ import annotations

import pytest

from claims_engine.services import feature_flags


@pytest.fixture(autouse=True)
def _reset_cache():
    feature_flags._cache = None
    yield
    feature_flags._cache = None


def test_bucket_is_stable_within_process() -> None:
    assert feature_flags.bucket("x", 1) == feature_flags.bucket("x", 1)
    assert 0 <= feature_flags.bucket("x", 1) < 100


def test_unknown_flag_disabled(session, tenant) -> None:
    assert not feature_flags.is_enabled(session, "nope", tenant.id)


def test_full_rollout(session, tenant) -> None:
    feature_flags.set_flag(session, "new_ui", enabled=True, rollout_pct=100, actor="user:1", tenant_id=tenant.id)
    assert feature_flags.is_enabled(session, "new_ui", tenant.id)


def test_disabled_flag(session, tenant) -> None:
    feature_flags.set_flag(session, "new_ui", enabled=False, rollout_pct=100, actor="user:1", tenant_id=tenant.id)
    assert not feature_flags.is_enabled(session, "new_ui", tenant.id)
