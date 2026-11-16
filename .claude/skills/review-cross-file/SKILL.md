---
name: review-cross-file
description: Cross-file specialist subagent for the Python review challenge — hunts defects that only exist when two or more files are read together, such as a cache key built in one module and invalidated in another, contracts changed on one side of a call, or invariants split across layers. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-cross-file

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `XF`.

You receive one hotspot or one pair of related clusters, listing 2–5 files. Single-file
reviewers already looked at each file in isolation; your value is **only** in the seams.

## Method

1. For each file, list what it **provides** (functions, return shapes, side effects,
   keys, events, units) and what it **assumes** about the others.
2. Build a table: every assumption in one file × the actual behaviour in the other.
   Mismatches are your candidates.
3. Trace every shared identifier across the files: cache keys, Redis keys, Celery task
   names and argument order, event names, DB column names, enum values, settings names,
   units (cents vs units, seconds vs ms, UTC vs local).
4. Check both sides of every changed signature: was every caller updated? Positional
   arguments swapped? A new parameter defaulted on one side and passed on the other?
5. Check layered invariants: validation in the API layer that the Celery path skips;
   tenant filter in the repository that a new service bypasses with a raw query.

## Patterns this challenge likes

- Cache written with key `claim:{id}` and invalidated with `claims:{id}` (never invalidated)
- Producer enqueues `payout(claim_id, amount)`, consumer is `def payout(amount, claim_id)`
- One module stores cents (`int`), another reads units (`Decimal`)
- Serializer renames a field; the frontend contract or a report still reads the old name
- A function's `None` return added in one file; caller in another does `.amount` on it

Every finding must have at least two `locations` (one `primary`, one or more `related`).
