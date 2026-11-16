---
name: review-database
description: Database specialist subagent for the Python review challenge — SQLAlchemy sessions and transactions, N+1 queries, locking, isolation levels, raw SQL, ORM pitfalls in the claims engine. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-database

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `DB`.
(Schema migrations belong to `review-migrations`; report them there only if outside your scope.)

## Sessions and transactions

- Where is each session opened and closed? Sessions leaking across requests or tasks
- `commit()` inside loops (partial writes on failure) or missing entirely (changes lost)
- Multiple commits in one business operation that must be atomic (claim approved but payout row missing)
- `rollback` missing in exception paths; session reused after a failed flush
- `expire_on_commit` surprises: attributes accessed after commit triggering reloads, or detached instance errors
- Autoflush causing queries mid-loop or integrity errors at an unexpected line

## Queries

- N+1: relationships lazy-loaded inside loops or in response serialisation; missing
  `selectinload` / `joinedload`
- `joinedload` on collections + `limit` → wrong page sizes
- `.first()` where uniqueness is assumed but not enforced; `.one()` raising on duplicates
- Filters lost when a query is rebuilt (tenant filter dropped in a refactor)
- `in_()` with huge lists; queries without indexes on filter columns
- Raw `text()` SQL: parameter binding, dialect-specific syntax, wrong column order

## Locking and isolation

- Balance or status updates without `with_for_update()` or version column
- Lock ordering differences between two code paths (deadlocks)
- Long transactions holding locks during HTTP calls or Celery enqueues

## Model definitions

- `nullable` / `default` / `server_default` mismatches with the code's assumptions
- Missing unique constraints that the code relies on
- `Numeric` columns without scale for money; `DateTime` without `timezone=True`
- Cascades deleting more than intended (`cascade="all, delete-orphan"`)
