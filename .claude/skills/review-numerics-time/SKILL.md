---
name: review-numerics-time
description: Money, numeric and time specialist subagent for the Python review challenge — Decimal vs float, rounding, currency, percentages, naive vs aware datetimes, time zones, DST and date-boundary bugs in claim deadlines and payouts. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-numerics-time

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `NUM`.

Every finding needs a **worked example with real numbers or timestamps** showing the
wrong result, e.g. "approved 1000.10, deductible 0.30, expected 999.80, code pays 999.7999…
truncated to 999.79".

## Money and numbers

- `float` anywhere in money paths: model fields, pydantic fields, JSON parsing
  (`json.loads` gives floats), pandas columns, `Decimal(0.1)` built from a float
- Rounding: `round()` uses banker's rounding; `quantize` without explicit `ROUND_HALF_UP`;
  rounding at the wrong step (per line vs total); truncation via `int()`
- Mixed `Decimal` and `float` arithmetic (TypeError or silent conversion)
- Percentages stored as 5 vs 0.05; basis points
- Currency assumed to have 2 decimals (JPY has 0, some have 3); amounts summed across currencies
- Integer cents vs decimal units mixed between modules
- Division by zero on empty sets (average claim amount with no claims)
- Pydantic `condecimal` / `max_digits` limits narrower than the DB column

## Time

- `datetime.utcnow()` / `datetime.now()` (naive) compared with aware datetimes
- Deadlines computed in UTC instead of the policy's time zone (claim filed at 23:30 local
  is "late")
- `date.today()` on the server vs the customer's date
- Adding `timedelta(days=30)` vs one calendar month; end-of-month (Jan 31 + 1 month)
- DST transitions: 23- or 25-hour days, non-existent or ambiguous local times
- `pytz` `localize` vs `replace(tzinfo=...)` (LMT offset bug)
- Inclusive vs exclusive end dates for coverage periods
- Timestamps stored without `timezone=True`; ISO strings parsed without offset
- Celery `eta`/`countdown` or cron schedules in the wrong zone

Use Python itself to check your examples when possible (`python3 -c ...`).
