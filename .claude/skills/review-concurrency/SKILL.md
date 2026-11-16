---
name: review-concurrency
description: Concurrency specialist subagent for the Python review challenge — blocking calls in asyncio/FastAPI, Celery retries and idempotency, race conditions, shared mutable state, locks, thread and process safety. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-concurrency

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `CON`.

For every finding, describe the **interleaving**: which two executions (requests, tasks,
retries, workers) run, in what order their steps happen, and what state results.

## asyncio / FastAPI

- `async def` routes calling blocking code: sync SQLAlchemy sessions, `requests`,
  `time.sleep`, file I/O, CPU-heavy pandas — the whole event loop stalls
- `def` (sync) routes are run in a threadpool: check they don't touch non-thread-safe globals
- Coroutines created but never awaited; `asyncio.create_task` without keeping a reference
- `asyncio.gather` without `return_exceptions` hiding partial failure
- Async context managers / sessions shared across requests
- Dependencies with `yield` that don't close on error

## Celery

- Tasks that are not idempotent but have `autoretry_for` / `retry()` / `acks_late=True`
  → double payouts, duplicate emails
- Task enqueued inside a DB transaction before commit (worker reads missing/old row),
  or after commit without outbox (lost on crash)
- `countdown`/`eta` with naive datetimes
- Retry without backoff or max retries; retry on non-transient errors
- Task signature changes without versioning (old messages in queue)
- Chord/group error handling

## Races and shared state

- Read-modify-write on balances/statuses without row locks (`SELECT ... FOR UPDATE`)
  or optimistic versioning
- Check-then-act (`if not exists: insert`) without a unique constraint
- Module-level caches/dicts mutated per request; `lru_cache` on functions with tenant input
- Global SQLAlchemy session or engine created at import in a forked worker
- Redis locks without expiry, or released by the wrong owner

Where possible, write a repro test that uses threads or two sessions to show the race.
