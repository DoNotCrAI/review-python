"""One-off: normalise legacy claim numbers (``C123`` -> ``CLM-0001-00000123``).

Runs in batches of 1,000 and commits each batch so it can be stopped and resumed; rows that
are already normalised are skipped, so re-running is safe.
"""
from __future__ import annotations

import re
import sys

from sqlalchemy import select

from claims_engine.db.session import SessionLocal
from claims_engine.models.claim import Claim

LEGACY = re.compile(r"^C(\d+)$")
BATCH = 1_000


def main() -> int:
    session = SessionLocal()
    last_id = 0
    updated = 0
    try:
        while True:
            batch = session.scalars(
                select(Claim).where(Claim.id > last_id).order_by(Claim.id).limit(BATCH)
            ).all()
            if not batch:
                break
            for claim in batch:
                match = LEGACY.match(claim.claim_number)
                if match:
                    claim.claim_number = f"CLM-{claim.tenant_id:04d}-{int(match.group(1)):08d}"
                    updated += 1
            last_id = batch[-1].id
            session.commit()
            print(f"processed up to id {last_id}, updated {updated}", file=sys.stderr)
    finally:
        session.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
