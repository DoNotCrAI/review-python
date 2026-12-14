"""Case reserves and recoveries (SPEC §13).

Reserves are the insurer's estimate of what a claim will still cost. Every change is an
append-only ledger entry. Adjusters have a reserve authority; larger reserves need a reserve
manager.
"""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from ..core.currency import convert
from ..core.errors import Conflict, Forbidden, NotFound
from ..core.money import ZERO, clamp_non_negative, quantize_money
from ..core.timeutils import utcnow
from ..models.claim import Claim, ClaimStatus
from ..models.reserve import Recovery, RecoveryStatus, ReserveEntry, ReserveKind
from ..repositories.claims import ClaimRepository
from ..repositories.policies import PolicyRepository
from ..repositories.reserves import RecoveryRepository, ReserveRepository
from ..schemas.reserve import RecoveryIn, ReserveSummary
from . import audit

# Reserve authority per role, in USD.
ADJUSTER_RESERVE_AUTHORITY = Decimal("25000.00")
CLOSED_STATUSES = frozenset({ClaimStatus.REJECTED, ClaimStatus.CLOSED})


def _claim_or_404(session: Session, tenant_id: int, claim_id: int) -> Claim:
    claim = ClaimRepository(session).get(claim_id, tenant_id=tenant_id)
    if claim is None:
        raise NotFound(f"claim {claim_id} not found")
    return claim


def set_reserve(
    session: Session,
    tenant_id: int,
    claim_id: int,
    *,
    kind: ReserveKind,
    amount: Decimal,
    reason: str,
    actor: str,
    roles: tuple[str, ...],
) -> ReserveEntry:
    claim = _claim_or_404(session, tenant_id, claim_id)
    if claim.status in CLOSED_STATUSES:
        raise Conflict(f"claim {claim.claim_number} is {claim.status.value}")

    reserves = ReserveRepository(session)
    current = reserves.current(claim.id, kind)
    delta = quantize_money(amount - current)
    if delta == ZERO:
        raise Conflict("reserve unchanged")

    delta_usd = convert(delta, claim.currency, "USD")
    if delta_usd > ADJUSTER_RESERVE_AUTHORITY and "reserve_manager" not in roles:
        raise Forbidden("reserve change exceeds adjuster authority")

    entry = ReserveEntry(
        tenant_id=tenant_id,
        claim_id=claim.id,
        kind=kind,
        currency=claim.currency,
        delta=delta,
        balance_after=quantize_money(amount),
        reason=reason,
        actor=actor,
    )
    reserves.add(entry)
    audit.record(
        session,
        tenant_id=tenant_id,
        entity="claim",
        entity_id=claim.id,
        action="reserve_changed",
        actor=actor,
        payload={"kind": kind.value, "from": str(current), "to": str(amount)},
    )
    session.commit()
    return entry


def release_reserves_for_payments(session: Session, tenant_id: int) -> int:
    """Nightly: reduce indemnity reserves by what was paid so outstanding = estimate - paid."""
    reserves = ReserveRepository(session)
    changed = 0
    for claim_id in reserves.claims_with_open_reserves(tenant_id):
        current = reserves.current(claim_id, ReserveKind.INDEMNITY)
        paid = reserves.paid_total(claim_id)
        if paid <= ZERO or current <= ZERO:
            continue
        new_balance = clamp_non_negative(current - paid)
        claim: Claim | None = session.get(Claim, claim_id)
        reserves.add(
            ReserveEntry(
                tenant_id=tenant_id,
                claim_id=claim_id,
                kind=ReserveKind.INDEMNITY,
                currency=claim.currency if claim else "USD",
                delta=new_balance - current,
                balance_after=new_balance,
                reason="released against payments",
                actor="system:reserve-release",
            )
        )
        changed += 1
    session.commit()
    return changed


def close_reserves(session: Session, tenant_id: int, claim: Claim, actor: str) -> None:
    """Zero all reserves when a claim is rejected or closed."""
    reserves = ReserveRepository(session)
    for kind in ReserveKind:
        current = reserves.current(claim.id, kind)
        if current == ZERO:
            continue
        reserves.add(
            ReserveEntry(
                tenant_id=tenant_id,
                claim_id=claim.id,
                kind=kind,
                currency=claim.currency,
                delta=-current,
                balance_after=ZERO,
                reason=f"claim {claim.status.value}",
                actor=actor,
            )
        )


# ------------------------------------------------------------------ recoveries


def register_recovery(
    session: Session, tenant_id: int, claim_id: int, data: RecoveryIn, actor: str
) -> Recovery:
    claim = _claim_or_404(session, tenant_id, claim_id)
    recovery = Recovery(
        tenant_id=tenant_id,
        claim_id=claim.id,
        kind=data.kind,
        counterparty=data.counterparty,
        currency=data.currency,
        expected_amount=data.expected_amount,
        expected_by=data.expected_by,
        notes=data.notes,
    )
    RecoveryRepository(session).add(recovery)
    session.flush()
    audit.record(
        session,
        tenant_id=tenant_id,
        entity="claim",
        entity_id=claim.id,
        action="recovery_registered",
        actor=actor,
        payload={"recovery_id": recovery.id, "kind": data.kind.value, "expected": str(data.expected_amount)},
    )
    session.commit()
    return recovery


def receive_recovery(
    session: Session, tenant_id: int, recovery_id: int, received_amount: Decimal, actor: str
) -> Recovery:
    recovery = RecoveryRepository(session).get(tenant_id, recovery_id)
    if recovery is None:
        raise NotFound(f"recovery {recovery_id} not found")
    if recovery.status is not RecoveryStatus.EXPECTED:
        raise Conflict(f"recovery {recovery_id} is {recovery.status.value}")

    claim = _claim_or_404(session, tenant_id, recovery.claim_id)
    policy = PolicyRepository(session).get_for_update(tenant_id, claim.policy_id)

    recovery.received_amount = received_amount
    recovery.received_at = utcnow()
    recovery.status = RecoveryStatus.RECEIVED

    # Money we got back from a third party is money the policyholder did not cost us:
    # give it back to the annual limit so the customer is not penalised for someone else's fault.
    if policy is not None:
        policy.remaining_limit += received_amount

    audit.record(
        session,
        tenant_id=tenant_id,
        entity="claim",
        entity_id=claim.id,
        action="recovery_received",
        actor=actor,
        payload={"recovery_id": recovery.id, "amount": str(received_amount)},
    )
    session.commit()
    return recovery


def write_off_recovery(session: Session, tenant_id: int, recovery_id: int, actor: str) -> Recovery:
    recovery = RecoveryRepository(session).get(tenant_id, recovery_id)
    if recovery is None:
        raise NotFound(f"recovery {recovery_id} not found")
    recovery.status = RecoveryStatus.WRITTEN_OFF
    audit.record(
        session,
        tenant_id=tenant_id,
        entity="claim",
        entity_id=recovery.claim_id,
        action="recovery_written_off",
        actor=actor,
        payload={"recovery_id": recovery.id},
    )
    session.commit()
    return recovery


def summary(session: Session, tenant_id: int, claim_id: int) -> ReserveSummary:
    claim = _claim_or_404(session, tenant_id, claim_id)
    reserves = ReserveRepository(session)
    indemnity = reserves.current(claim.id, ReserveKind.INDEMNITY)
    expense = reserves.current(claim.id, ReserveKind.EXPENSE)
    paid = reserves.paid_total(claim.id)
    recovered = RecoveryRepository(session).received_total(claim.id)
    return ReserveSummary(
        claim_id=claim.id,
        currency=claim.currency,
        indemnity=indemnity,
        expense=expense,
        paid=paid,
        recovered=recovered,
        incurred=quantize_money(indemnity + expense + paid - recovered),
    )
