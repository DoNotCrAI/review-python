from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from claims_engine.core.errors import CoverageError
from claims_engine.models import PolicyStatus
from claims_engine.services.coverage import check_coverage, check_filed_in_time

from .conftest import make_claim, make_policy


def test_lapsed_policy_not_covered(tenant) -> None:
    policy = make_policy(tenant, status=PolicyStatus.LAPSED)
    with pytest.raises(CoverageError):
        check_coverage(policy, make_claim(tenant, policy))


def test_incident_outside_period(tenant) -> None:
    policy = make_policy(tenant)
    claim = make_claim(tenant, policy, incident_date=date(2024, 12, 31))
    with pytest.raises(CoverageError):
        check_coverage(policy, claim)


def test_filed_on_last_day_late_evening_local_time_is_on_time(tenant) -> None:
    """Incident 2025-06-01, window 30 days -> deadline 2025-07-01 (New York).
    Filed 2025-07-01 23:30 EDT == 2025-07-02 03:30 UTC: still on time."""
    policy = make_policy(tenant, filing_window_days=30, timezone="America/New_York")
    claim = make_claim(
        tenant,
        policy,
        incident_date=date(2025, 6, 1),
        filed_at=datetime(2025, 7, 2, 3, 30, tzinfo=timezone.utc),
    )
    check_filed_in_time(policy, claim)


def test_filed_one_day_late(tenant) -> None:
    policy = make_policy(tenant, filing_window_days=30, timezone="America/New_York")
    claim = make_claim(
        tenant,
        policy,
        incident_date=date(2025, 6, 1),
        filed_at=datetime(2025, 7, 3, 4, 0, tzinfo=timezone.utc),
    )
    with pytest.raises(CoverageError):
        check_filed_in_time(policy, claim)
