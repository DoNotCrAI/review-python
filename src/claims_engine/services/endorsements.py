"""Mid-term policy endorsements (SPEC §32).

An endorsement changes the annual limit, deductible or annual premium from an effective date.
The premium difference is charged (or credited) pro rata for the rest of the period.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from ..core.errors import Conflict, NotFound
from ..core.money import ZERO, quantize_money
from ..models.billing import PremiumInvoice
from ..models.endorsement import Endorsement
from ..models.policy import Policy, PolicyStatus
from ..repositories.billing import BillingRepository
from ..repositories.policies import PolicyRepository
from . import audit

ENDORSABLE = ("annual_limit", "deductible", "annual_premium")


def premium_adjustment(policy: Policy, new_premium: Decimal, effective: date) -> Decimal:
    days_left = (policy.coverage_end - effective).days
    total_days = (policy.coverage_end - policy.coverage_start).days + 1
    return quantize_money((new_premium - policy.annual_premium) * days_left / total_days)


def endorse(
    session: Session,
    tenant_id: int,
    policy_id: int,
    effective: date,
    changes: dict[str, Decimal],
    actor: str,
) -> Endorsement:
    policy = PolicyRepository(session).get_for_update(tenant_id, policy_id)
    if policy is None:
        raise NotFound(f"policy {policy_id} not found")
    if policy.status is not PolicyStatus.ACTIVE:
        raise Conflict(f"policy {policy.policy_number} is {policy.status.value}")
    if not policy.coverage_start <= effective <= policy.coverage_end:
        raise Conflict("effective date outside the coverage period")
    unknown = set(changes) - set(ENDORSABLE)
    if unknown:
        raise Conflict(f"cannot endorse {', '.join(sorted(unknown))}")

    previous: dict[str, Any] = {k: str(getattr(policy, k)) for k in changes}
    adjustment = ZERO
    if "annual_premium" in changes:
        adjustment = premium_adjustment(policy, changes["annual_premium"], effective)

    if "annual_limit" in changes:
        delta = changes["annual_limit"] - policy.annual_limit
        policy.remaining_limit += delta
    for key, value in changes.items():
        setattr(policy, key, value)

    if adjustment > ZERO:
        sequence = len(BillingRepository(session).invoices_for_policy(tenant_id, policy.id)) + 1
        session.add(
            PremiumInvoice(
                tenant_id=tenant_id,
                policy_id=policy.id,
                sequence=sequence,
                period_start=effective,
                period_end=policy.coverage_end,
                due_date=effective,
                amount=adjustment,
            )
        )
    elif adjustment < ZERO:
        policy.credit_balance += -adjustment

    endorsement = Endorsement(
        tenant_id=tenant_id,
        policy_id=policy.id,
        effective_date=effective,
        changes={k: str(v) for k, v in changes.items()},
        previous=previous,
        premium_adjustment=adjustment,
        created_by=actor,
    )
    session.add(endorsement)
    session.flush()
    audit.record(
        session,
        tenant_id=tenant_id,
        entity="policy",
        entity_id=policy.id,
        action="endorsed",
        actor=actor,
        payload={"endorsement_id": endorsement.id, "changes": endorsement.changes, "previous": previous},
    )
    session.commit()
    return endorsement
