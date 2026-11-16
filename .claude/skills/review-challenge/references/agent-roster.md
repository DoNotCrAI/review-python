# Agent roster

All skills live in `.claude/skills/`. The orchestrator (`review-challenge`) spawns a
general-purpose subagent per task and tells it to invoke one of these skills.

| Phase | Skill | Role | Output |
|---|---|---|---|
| 1 | `review-recon` | Map the system, invariants, spec claims, hotspots, commit story | `context/*.md` |
| 2 | `review-security` | Injection, deserialization, authn/authz, tenant isolation, secrets, SSRF, path traversal | `findings/` |
| 2 | `review-logic` | Business rules, state machines, edge cases, off-by-one, wrong conditions | `findings/` |
| 2 | `review-concurrency` | asyncio blocking, Celery retries/idempotency, races, locks, shared state | `findings/` |
| 2 | `review-database` | SQLAlchemy sessions, transactions, N+1, locking, isolation, raw SQL | `findings/` |
| 2 | `review-migrations` | Alembic: locks, irreversibility, data loss, ordering, defaults | `findings/` |
| 2 | `review-numerics-time` | Decimal vs float, rounding, currency, time zones, DST, date boundaries | `findings/` |
| 2 | `review-pandas` | dtypes, NaN, chained assignment, joins, groupby, memory | `findings/` |
| 2 | `review-api-contract` | FastAPI routes, pydantic models, status codes, validation, pagination, versioning | `findings/` |
| 2 | `review-error-handling` | Exceptions, retries, logging, observability, partial failure | `findings/` |
| 2 | `review-performance` | Algorithmic cost, I/O in loops, caching, memory, startup | `findings/` |
| 2 | `review-tests` | Tests that pass but lie, over-mocking, missing cases, flaky tests | `findings/` |
| 2 | `review-lint` | Python idioms, typing, mutable defaults, dead code, ruff/mypy results | `findings/` |
| 2 | `review-infra` | Dockerfile, compose, Terraform, CI, runtime config | `findings/` |
| 2 | `review-dependencies` | Pins, vulnerable or abandoned packages, lockfile drift, supply chain | `findings/` |
| 2 | `review-spec-drift` | Code vs `SPEC.md`, commit messages vs real changes | `findings/` |
| 3 | `review-cross-file` | Defects that only exist across 2+ files | `findings/` |
| 4 | `review-verify` | Independent skeptic: prove or refute each candidate | `verified/` |
| 5 | `review-red-team` | Attack weak findings, hunt uncovered areas and missing bug classes | `rounds/` |
| 6 | `review-judge` | Dedupe, calibrate severity, rank, write the report | `final/` |

## Typical agent count for one run (passes = 2, no sharding)

- Recon: 1
- Finders: 15 skills × 2 passes = 30
- Cross-file: 4–10
- Verifiers: ~1 per medium+ cluster, 2 per high/critical, tie-breakers as needed → 40–80
- Red team: 1–3 rounds, plus their verifiers
- Judge: 1

Expect roughly 80–130 subagents per full run.
