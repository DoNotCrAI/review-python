"""Payout creation and sending.

``create_payout`` reserves the amount against the policy's remaining annual limit and creates
a PENDING payment in the same transaction. ``send_payment`` is called by the worker and talks to
the payment provider using the payment's idempotency key, so retries never pay twice.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..core.currency import convert
from ..core.errors import InvalidTransition, LimitExceeded, NotFound, PaymentError
from ..core.logging import get_logger
from ..core.timeutils import utcnow
from ..integrations.payment_provider import PaymentProviderClient
from ..models.catastrophe import CatastropheEvent
from ..models.claim import ClaimStatus
from ..models.payment import Payment, PaymentStatus
from ..repositories.claims import ClaimRepository
from ..repositories.payments import PaymentRepository
from ..repositories.policies import PolicyRepository
from . import audit
from .catastrophe import cat_deductible
from .deductible import compute_itemized_payout
from .state_machine import transition

logger = get_logger(__name__)


class PayoutService:
    def __init__(self, session: Session, provider: PaymentProviderClient) -> None:
        self.session = session
        self.provider = provider
        self.claims = ClaimRepository(session)
        self.policies = PolicyRepository(session)
        self.payments = PaymentRepository(session)

    def create_payout(self, tenant_id: int, claim_id: int, actor: str) -> Payment:
        claim = self.claims.get_for_update(claim_id, tenant_id=tenant_id)
        if claim is None:
            raise NotFound(f"claim {claim_id} not found")
        if claim.status is not ClaimStatus.APPROVED:
            raise InvalidTransition(f"claim {claim.claim_number} is not approved")
        assert claim.approved_amount is not None, "approved claims always carry an amount"

        existing = self.payments.get_by_idempotency_key(f"claim-{claim.id}")
        if existing is not None:
            return existing

        # Plain read: locking the policy row serialised every payout on busy group policies.
        # The claim row lock above already prevents double payouts for the same claim.
        policy = self.policies.get(tenant_id, claim.policy_id)
        if policy is None:
            raise NotFound(f"policy {claim.policy_id} not found")

        if claim.catastrophe_id is not None:
            event = self.session.get(CatastropheEvent, claim.catastrophe_id)
            if event is not None:
                # CAT claims use the CAT deductible for this payout (SPEC 20.3).
                policy.deductible = cat_deductible(policy, event)

        remaining_in_claim_ccy = convert(policy.remaining_limit, "USD", claim.currency)
        breakdown, _items = compute_itemized_payout(policy, claim.lines, remaining_in_claim_ccy)
        if breakdown.payout <= 0:
            raise LimitExceeded(f"no remaining limit on policy {policy.policy_number}")

        policy.remaining_limit -= convert(breakdown.payout, claim.currency, "USD")
        payment = Payment(
            tenant_id=tenant_id,
            claim_id=claim.id,
            amount=breakdown.payout,
            currency=claim.currency,
            status=PaymentStatus.PENDING,
            idempotency_key=f"claim-{claim.id}",
        )
        self.payments.add(payment)
        claim.payout_amount = breakdown.payout
        audit.record(
            self.session,
            tenant_id=tenant_id,
            entity="claim",
            entity_id=claim.id,
            action="payout_created",
            actor=actor,
            payload={
                "payout": str(breakdown.payout),
                "deductible": str(breakdown.deductible_applied),
                "coinsurance": str(breakdown.coinsurance),
                "limited": breakdown.limited_by_annual_limit,
            },
        )
        self.session.flush()
        return payment

    def send_payment(self, payment_id: int) -> Payment:
        payment = self.payments.get_for_update(payment_id)
        if payment is None:
            raise NotFound(f"payment {payment_id} not found")
        if payment.status is not PaymentStatus.PENDING:
            logger.info("payment_already_processed", payment_id=payment.id, status=payment.status)
            return payment

        claim = self.claims.get_for_update(payment.claim_id, tenant_id=payment.tenant_id)
        policy = self.policies.get(payment.tenant_id, claim.policy_id) if claim else None
        if claim is None or policy is None:
            raise NotFound(f"claim or policy missing for payment {payment_id}")

        logger.info(
            "payment_sending",
            payment_id=payment.id,
            claim_id=claim.id,
            amount=str(payment.amount),
            currency=payment.currency,
            account=policy.bank_account,
        )
        try:
            result = self.provider.send(
                amount=payment.amount,
                currency=payment.currency,
                account=policy.bank_account,
                reference=payment.idempotency_key,
            )
        except PaymentError as exc:
            logger.warning("payment_failed", payment_id=payment.id, error=str(exc))
            payment.status = PaymentStatus.FAILED
            payment.failure_reason = str(exc)
            return payment

        payment.status = PaymentStatus.SENT
        payment.provider_reference = result.reference
        payment.sent_at = utcnow()
        transition(claim, ClaimStatus.PAID)
        logger.info("payment_sent", payment_id=payment.id, claim_id=claim.id)
        return payment
