from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

os.environ.setdefault("CLAIMS_JWT_SECRET", "test-secret")
os.environ.setdefault("CLAIMS_INTERNAL_API_KEY", "test-internal-key")
os.environ.setdefault("CLAIMS_DATABASE_URL", os.environ.get("TEST_DATABASE_URL", "sqlite+pysqlite:///:memory:"))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from claims_engine.db.base import Base  # noqa: E402
from claims_engine.models import Claim, ClaimLine, ClaimStatus, Policy, PolicyStatus, Tenant  # noqa: E402


@pytest.fixture()
def engine():
    url = os.environ["CLAIMS_DATABASE_URL"]
    eng = create_engine(url)
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)


@pytest.fixture()
def session(engine) -> Iterator[Session]:
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as s:
        yield s


@pytest.fixture()
def tenant(session: Session) -> Tenant:
    t = Tenant(name="Acme Mutual", slug="acme", timezone="America/New_York")
    session.add(t)
    session.flush()
    return t


def make_policy(tenant: Tenant, **overrides) -> Policy:
    values = dict(
        tenant_id=tenant.id,
        policy_number="POL-1001",
        holder_name="Jordan Avery",
        holder_email="jordan.avery@example.com",
        bank_account="GB33BUKB20201555555555",
        timezone="America/New_York",
        status=PolicyStatus.ACTIVE,
        coverage_start=date(2025, 1, 1),
        coverage_end=date(2025, 12, 31),
        annual_limit=Decimal("50000.00"),
        remaining_limit=Decimal("50000.00"),
        deductible=Decimal("250.00"),
        coinsurance_pct=Decimal("20.00"),
        filing_window_days=30,
    )
    values.update(overrides)
    return Policy(**values)


def make_claim(tenant: Tenant, policy: Policy, **overrides) -> Claim:
    values = dict(
        tenant_id=tenant.id,
        policy_id=policy.id,
        policy=policy,
        claim_number="CLM-0001-00000001",
        status=ClaimStatus.SUBMITTED,
        incident_date=date(2025, 6, 1),
        filed_at=datetime(2025, 6, 2, 14, 0, tzinfo=timezone.utc),
        description="Water damage in kitchen",
        claimed_amount=Decimal("1200.00"),
        lines=[ClaimLine(code="WD-01", description="Floor repair", amount=Decimal("1200.00"))],
    )
    values.update(overrides)
    return Claim(**values)


@pytest.fixture()
def policy(session: Session, tenant: Tenant) -> Policy:
    p = make_policy(tenant)
    session.add(p)
    session.flush()
    return p
