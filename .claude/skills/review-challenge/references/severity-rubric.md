# Severity rubric

| Severity | Definition | Python / claims-engine examples |
|---|---|---|
| **critical** | Exploitable security hole, money paid wrong, data lost or corrupted, or outage under normal use | `pickle.loads` on user input; payout task runs twice on retry; float rounding pays the wrong amount; migration drops a column with data |
| **high** | Wrong results or serious degradation in realistic conditions; security weakness needing an extra step | Naive datetime makes claims expire a day early; N+1 query on the claims list; missing tenant filter on one endpoint |
| **medium** | Wrong in edge cases, or a reliability or maintenance problem likely to cause a bug soon | Mutable default argument in a helper used twice; retry without backoff; test that asserts nothing meaningful |
| **low** | Minor correctness or clarity issue with limited impact | Misleading log message; overly broad `except` that still re-raises; missing index on a small table |
| **nit** | Style, naming, typing polish | Unused import, inconsistent naming, missing type hint |

## Calibration rules

- Rate by **realistic impact in this system**, not by bug class. The same N+1 query is
  high on the claims list endpoint and low on an admin page with 10 rows.
- **Money and claim state** are the business core: wrong amounts or wrong state
  transitions start at `high`.
- If exploitation needs an authenticated admin, drop one level.
- A bug in code the PR did not touch (`introduced_by: base`) keeps its severity but
  ranks after PR-introduced bugs of the same severity.
- Never raise severity to make a finding look important. The judge lowers inflated ones.
