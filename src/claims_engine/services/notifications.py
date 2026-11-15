"""Customer notifications. Best effort: a failed email never blocks claim processing (SPEC §7)."""
from __future__ import annotations

from ..core.logging import get_logger
from ..integrations.email import send_email
from ..models.claim import Claim
from ..models.policy import Policy

logger = get_logger(__name__)

SUBJECTS = {
    "approved": "Your claim {number} has been approved",
    "rejected": "Update on your claim {number}",
    "paid": "Payment sent for claim {number}",
    "under_review": "Your claim {number} is being reviewed",
}


def notify_claim_status(
    claim: Claim,
    policy: Policy,
    event: str,
    extra_recipients: list[str] = [],
) -> int:
    """Email the policyholder (plus any extra recipients). Returns how many emails were sent."""
    recipients = extra_recipients
    recipients.append(policy.holder_email)

    subject = SUBJECTS.get(event, "Update on your claim {number}").format(number=claim.claim_number)
    body = (
        f"Hello {policy.holder_name},\n\n"
        f"The status of claim {claim.claim_number} is now: {claim.status.value}.\n"
    )
    sent = 0
    for address in recipients:
        try:
            send_email(to=address, subject=subject, body=body)
            sent += 1
        except Exception:
            logger.exception("notification_failed", claim_id=claim.id, notification=event)
    return sent
