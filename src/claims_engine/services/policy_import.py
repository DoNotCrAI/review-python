"""Bulk policy import from the policy-admin CSV export (SPEC §17).

CSV columns (template ``docs/policy_import_template.csv``)::

    policy_number, holder_name, holder_email, bank_account, timezone, coverage_start,
    coverage_end, annual_limit, deductible, coinsurance_pct, filing_window_days,
    annual_premium, billing_frequency

Rows are upserted on policy_number. Invalid rows are skipped and reported; valid rows are
imported. Amounts are in USD.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.logging import get_logger
from ..models.policy import Policy, PolicyStatus
from . import audit

logger = get_logger(__name__)

REQUIRED_COLUMNS = (
    "policy_number",
    "holder_name",
    "holder_email",
    "bank_account",
    "timezone",
    "coverage_start",
    "coverage_end",
    "annual_limit",
    "deductible",
    "coinsurance_pct",
)
OPTIONAL_DEFAULTS: dict[str, Any] = {
    "filing_window_days": 90,
    "annual_premium": 0,
    "billing_frequency": "annual",
}
BILLING_FREQUENCIES = {"annual", "quarterly", "monthly"}


@dataclass
class RowError:
    row: int
    policy_number: str
    error: str


@dataclass
class ImportResult:
    created: int = 0
    updated: int = 0
    errors: list[RowError] = field(default_factory=list)

    @property
    def total(self) -> int:
        return self.created + self.updated + len(self.errors)


def read_policy_csv(data: bytes) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(data))
    df.columns = [c.strip().lower() for c in df.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"missing columns: {', '.join(missing)}")
    for column, default in OPTIONAL_DEFAULTS.items():
        if column not in df.columns:
            df[column] = default
    df["coverage_start"] = pd.to_datetime(df["coverage_start"]).dt.date
    df["coverage_end"] = pd.to_datetime(df["coverage_end"]).dt.date
    df["holder_email"] = df["holder_email"].str.strip().str.lower()
    return df


def _money(value: Any) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError) as exc:
        raise ValueError(f"invalid amount {value!r}") from exc
    if amount.is_nan() or amount < 0:
        raise ValueError(f"invalid amount {value!r}")
    return amount.quantize(Decimal("0.01"))


def validate_row(row: pd.Series) -> dict[str, Any]:
    if not str(row["policy_number"]).strip():
        raise ValueError("policy_number is empty")
    if "@" not in str(row["holder_email"]):
        raise ValueError("holder_email is invalid")
    try:
        ZoneInfo(str(row["timezone"]))
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"unknown timezone {row['timezone']!r}") from exc
    if row["coverage_end"] < row["coverage_start"]:
        raise ValueError("coverage_end before coverage_start")
    frequency = str(row["billing_frequency"]).strip().lower()
    if frequency not in BILLING_FREQUENCIES:
        raise ValueError(f"unknown billing_frequency {frequency!r}")

    return {
        "policy_number": str(row["policy_number"]).strip(),
        "holder_name": str(row["holder_name"]).strip(),
        "holder_email": row["holder_email"],
        "bank_account": str(row["bank_account"]).strip(),
        "timezone": str(row["timezone"]),
        "coverage_start": row["coverage_start"],
        "coverage_end": row["coverage_end"],
        "annual_limit": _money(row["annual_limit"]),
        "deductible": _money(row["deductible"]),
        # Percent, as in the policy-admin export (20 = 20 %).
        "coinsurance_pct": Decimal(str(row["coinsurance_pct"])),
        "filing_window_days": int(row["filing_window_days"]),
        "annual_premium": _money(row["annual_premium"]),
        "billing_frequency": frequency,
    }


def import_policies(session: Session, tenant_id: int, data: bytes, actor: str) -> ImportResult:
    df = read_policy_csv(data)
    result = ImportResult()

    for index, row in df.iterrows():
        line = int(index) + 2  # header is line 1
        try:
            values = validate_row(row)
        except (ValueError, TypeError) as exc:
            result.errors.append(RowError(line, str(row.get("policy_number", "")), str(exc)))
            continue

        policy = session.scalars(
            select(Policy).where(Policy.policy_number == values["policy_number"])
        ).first()
        if policy is None:
            policy = Policy(tenant_id=tenant_id, status=PolicyStatus.ACTIVE, **values)
            policy.remaining_limit = values["annual_limit"]
            session.add(policy)
            result.created += 1
        else:
            for key, value in values.items():
                setattr(policy, key, value)
            policy.remaining_limit = values["annual_limit"]
            result.updated += 1

    audit.record(
        session,
        tenant_id=tenant_id,
        entity="policy_import",
        entity_id=0,
        action="policies_imported",
        actor=actor,
        payload={"created": result.created, "updated": result.updated, "errors": len(result.errors)},
    )
    session.commit()
    logger.info("policy_import_finished", extra={"tenant_id": tenant_id, "total": result.total})
    return result


def errors_csv(errors: list[RowError]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["row", "policy_number", "error"])
    for error in errors:
        writer.writerow([error.row, error.policy_number, error.error])
    return buffer.getvalue()
