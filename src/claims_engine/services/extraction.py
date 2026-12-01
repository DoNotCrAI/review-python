"""Invoice extraction from uploaded PDFs (SPEC §24).

Repair invoices and medical bills are uploaded as PDFs. We extract the text with poppler's
``pdftotext`` (installed in the worker image), find the invoice total and flag claims whose
claimed amount differs from the document by more than 10 %.
"""
from __future__ import annotations

import re
import subprocess
from decimal import Decimal, InvalidOperation

from sqlalchemy.orm import Session

from ..core.logging import get_logger
from ..models.attachment import Attachment
from ..models.claim import Claim
from .attachments import local_path

logger = get_logger(__name__)

TOTAL_PATTERN = re.compile(
    r"(?:TOTAL|Total|Amount due|Grand total)\s*:?\s*(?:[A-Z]{3}|[$€£¥])?\s*((?:\d+[.,\s]?)+)"
)
MISMATCH_TOLERANCE = Decimal("0.10")


def pdf_text(path: str) -> str:
    result = subprocess.run(
        f"pdftotext -layout '{path}' -",
        shell=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        raise RuntimeError(f"pdftotext failed: {result.stderr.strip()}")
    return result.stdout


def parse_amount(raw: str) -> Decimal | None:
    """Parse '1,234.56', '1.234,56' or '1234' into a Decimal."""
    cleaned = raw.strip().replace(" ", "")
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(",", "")
    else:
        cleaned = cleaned.replace(",", ".")
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def find_total(text: str) -> Decimal | None:
    totals = [parse_amount(m.group(1)) for m in TOTAL_PATTERN.finditer(text)]
    totals = [t for t in totals if t is not None]
    return max(totals) if totals else None


def extract_attachment(session: Session, attachment: Attachment) -> Decimal | None:
    if attachment.content_type != "application/pdf":
        return None
    text = pdf_text(local_path(attachment.tenant_id, attachment.filename))
    total = find_total(text)
    attachment.meta = {**attachment.meta, "extracted_total": str(total) if total is not None else None}

    claim = session.get(Claim, attachment.claim_id)
    if claim is not None and total is not None:
        difference = abs(claim.claimed_amount - total) / max(total, Decimal("0.01"))
        if difference > MISMATCH_TOLERANCE:
            flags = claim.fraud_flags or []
            if "invoice_mismatch" not in flags:
                flags.append("invoice_mismatch")
            claim.fraud_flags = flags
            logger.info("invoice_mismatch", claim_id=claim.id, claimed=str(claim.claimed_amount), found=str(total))
    session.commit()
    return total
