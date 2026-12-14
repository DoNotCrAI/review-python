"""Coverage checks: is this claim covered by this policy at all?"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from ..core.errors import CoverageError
from ..models.claim import Claim
from ..models.policy import Policy, PolicyStatus


def check_policy_active(policy: Policy) -> None:
    if policy.status is not PolicyStatus.ACTIVE:
        raise CoverageError(f"policy {policy.policy_number} is {policy.status.value}")


def check_incident_in_period(policy: Policy, claim: Claim) -> None:
    if not (policy.coverage_start <= claim.incident_date <= policy.coverage_end):
        raise CoverageError(
            f"incident {claim.incident_date} outside coverage "
            f"{policy.coverage_start}..{policy.coverage_end}"
        )


def filing_deadline(policy: Policy, claim: Claim) -> date:
    """Last calendar day (policy time zone) on which the claim may be filed, inclusive."""
    return claim.incident_date + timedelta(days=policy.filing_window_days)


def check_filed_in_time(policy: Policy, claim: Claim) -> None:
    """The claim must be filed before the end of the deadline day (policy time zone)."""
    deadline_at = datetime.combine(filing_deadline(policy, claim), time.max)
    filed_at = claim.filed_at.replace(tzinfo=None)
    if filed_at > deadline_at:
        raise CoverageError(
            f"claim filed at {filed_at:%Y-%m-%d %H:%M}, deadline was {deadline_at:%Y-%m-%d} "
            f"({policy.timezone})"
        )


def check_coverage(policy: Policy, claim: Claim) -> None:
    check_policy_active(policy)
    check_incident_in_period(policy, claim)
    check_filed_in_time(policy, claim)
