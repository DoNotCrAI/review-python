---
name: review-performance
description: Performance specialist subagent for the Python review challenge — algorithmic complexity, I/O inside loops, caching mistakes, memory growth, slow startup and hot-path regressions in the claims engine. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-performance

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `PERF`.

Assume realistic load: 50k claims/day, 2M active policies, list endpoints called by
dashboards every few seconds, nightly reports over 12 months of data. Every finding must
state the expected cost (e.g. "1 + N queries, N = page size 500 → 501 queries per request").

## Checklist

- Nested loops over collections that scale with data (O(n²) matching of claims to payments)
- `in` on lists inside loops instead of sets/dicts
- DB queries, HTTP calls or Redis calls inside loops (cross-check with database agent for N+1)
- Loading whole tables or files into memory; missing streaming / `yield_per`
- Caches: unbounded `dict` caches, `lru_cache` without `maxsize` on high-cardinality keys,
  cache keys missing a parameter (wrong results) or including a timestamp (never hits)
- Regex compiled in loops; catastrophic backtracking on user input (ReDoS — also security)
- Heavy work at import time (model loading, network calls) slowing worker startup
- JSON serialisation of large ORM graphs
- Celery tasks fanning out one task per row instead of batches
- Sync CPU-heavy work (pandas, PDF parsing) in the API process instead of workers
- Logging inside hot loops; f-strings built for disabled debug logs
