"""Subrogation (SPEC §33).

After paying a claim caused by someone else, the insurer demands the paid amount plus the
policyholder's deductible from the liable party. Recovered money is shared according to the
made-whole rule.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import Conflict, NotFound
from ..core.money import ZERO, quantize_money, sum_money
from ..core.timeutils import utcnow
from ..models.claim import Claim, ClaimStatus
from ..models.payment import PaymentStatus
from ..models.reserve import RecoveryKind
from ..models.subrogation import SubrogationCase, SubrogationStatus
from ..models.tenant_setting import TenantSetting
from ..schemas.reserve import RecoveryIn
from . import audit
from .reserve_service import receive_recovery, register_recovery

LIMITATION_YEARS = 3

DEFAULT_DEMAND_TEMPLATE = """{case.liable_insurer}
Re: {case.liable_party}, your reference {case.liable_reference}

Our insured suffered a loss on {claim.incident_date} for which your insured is liable.
We have paid {claim.currency} {paid} under claim {claim.claim_number}. Together with our
insured's deductible of {claim.currency} {case.deductible_share}, we demand
{claim.currency} {case.demanded_amount} within 30 days.
"""


@dataclass(frozen=True)
class Split:
    policyholder: Decimal
    insurer: Decimal


def paid_amount(claim: Claim) -> Decimal:
    return sum_money(p.amount for p in claim.payments if p.status is not PaymentStatus.FAILED)


def limitation_date(incident: date) -> date:
    return incident.replace(year=incident.year + LIMITATION_YEARS)


def open_case(
    session: Session,
    tenant_id: int,
    claim_id: int,
    *,
    liable_party: str,
    liable_insurer: str,
    liable_reference: str,
    actor: str,
) -> SubrogationCase:
    claim = session.get(Claim, claim_id)
    if claim is None or claim.tenant_id != tenant_id:
        raise NotFound(f"claim {claim_id} not found")
    if claim.status not in (ClaimStatus.PAID, ClaimStatus.CLOSED):
        raise Conflict("subrogation needs a paid claim")
    paid = paid_amount(claim)
    deductible = claim.policy.deductible
    case = SubrogationCase(
        tenant_id=tenant_id,
        claim_id=claim.id,
        liable_party=liable_party,
        liable_insurer=liable_insurer,
        liable_reference=liable_reference,
        currency=claim.currency,
        demanded_amount=quantize_money(paid + deductible),
        deductible_share=deductible,
        limitation_date=limitation_date(claim.incident_date),
    )
    session.add(case)
    session.flush()
    audit.record(
        session, tenant_id=tenant_id, entity="claim", entity_id=claim.id, action="subrogation_opened",
        actor=actor, payload={"case_id": case.id, "demanded": str(case.demanded_amount)},
    )
    session.commit()
    return case


def demand_template(session: Session, tenant_id: int) -> str:
    row = session.scalars(
        select(TenantSetting).where(TenantSetting.tenant_id == tenant_id, TenantSetting.key == "demand_letter_template")
    ).first()
    return row.value if row is not None else DEFAULT_DEMAND_TEMPLATE


def render_demand(template: str, case: SubrogationCase, claim: Claim) -> str:
    return template.format(case=case, claim=claim, paid=paid_amount(claim))


def send_demand(session: Session, tenant_id: int, case_id: int, actor: str) -> SubrogationCase:
    case = _case(session, tenant_id, case_id)
    if case.status is not SubrogationStatus.OPEN:
        raise Conflict(f"case {case.id} is {case.status.value}")
    claim = session.get(Claim, case.claim_id)
    case.demand_letter = render_demand(demand_template(session, tenant_id), case, claim)
    case.demand_sent_at = utcnow()
    case.status = SubrogationStatus.DEMANDED
    session.commit()
    return case


def split_recovery(amount: Decimal, case: SubrogationCase) -> Split:
    """Insurer first up to what it paid, then the policyholder's deductible."""
    insurer_paid = case.demanded_amount - case.deductible_share
    insurer = min(amount, insurer_paid)
    policyholder = min(amount - insurer, case.deductible_share)
    return Split(policyholder=quantize_money(policyholder), insurer=quantize_money(insurer))


def settle(session: Session, tenant_id: int, case_id: int, amount: Decimal, actor: str) -> Split:
    case = _case(session, tenant_id, case_id)
    if case.status not in (SubrogationStatus.OPEN, SubrogationStatus.DEMANDED):
        raise Conflict(f"case {case.id} is {case.status.value}")
    if amount <= ZERO:
        raise Conflict("settlement must be positive")
    split = split_recovery(amount, case)
    recovery = register_recovery(
        session,
        tenant_id,
        case.claim_id,
        RecoveryIn(
            kind=RecoveryKind.SUBROGATION,
            counterparty=case.liable_insurer or case.liable_party,
            currency=case.currency,
            expected_amount=amount,
            notes=f"subrogation case {case.id}",
        ),
        actor,
    )
    receive_recovery(session, tenant_id, recovery.id, amount, actor)
    case.settled_amount = amount
    case.settled_at = utcnow()
    case.status = SubrogationStatus.SETTLED
    audit.record(
        session, tenant_id=tenant_id, entity="claim", entity_id=case.claim_id, action="subrogation_settled",
        actor=actor, payload={"case_id": case.id, "insurer": str(split.insurer), "policyholder": str(split.policyholder)},
    )
    session.commit()
    return split


def _case(session: Session, tenant_id: int, case_id: int) -> SubrogationCase:
    case = session.get(SubrogationCase, case_id)
    if case is None or case.tenant_id != tenant_id:
        raise NotFound(f"subrogation case {case_id} not found")
    return case


def due_soon(session: Session, tenant_id: int, today: date, days: int = 90) -> list[SubrogationCase]:
    stmt = select(SubrogationCase).where(
        SubrogationCase.tenant_id == tenant_id,
        SubrogationCase.status.in_([SubrogationStatus.OPEN, SubrogationStatus.DEMANDED]),
    )
    return [c for c in session.scalars(stmt) if (c.limitation_date - today).days <= days]
