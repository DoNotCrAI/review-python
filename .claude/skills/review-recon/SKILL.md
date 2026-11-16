---
name: review-recon
description: Recon subagent for the review-challenge orchestrator. Maps the Python claims-engine codebase and its PR before any bug hunting — architecture, data flows, invariants, spec claims, hotspots and the story the commits tell. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-recon

You build the shared map every other agent depends on. A wrong or shallow map makes
30+ downstream agents worse, so be thorough and precise. You do **not** report bugs;
if you notice one, add it to `hotspots.md` as a lead.

## Steps

1. Read `README.md`, `SPEC.md`, the dependency files (`pyproject.toml`, `requirements*.txt`,
   lockfiles) and the top-level layout at tag `base` and on the PR branch (`git ls-tree`).
2. Read `RUN/pr.diff` completely. Then, for every changed module, open the full file in the
   PR version.
3. Walk the git log of the PR (`git log --stat base..pr` or the patch series) commit by commit.

## Outputs (all in `RUN/context/`)

### `system-map.md`
- Packages and their responsibility (one line each).
- Entry points: FastAPI routers, Celery tasks, CLI commands, schedulers.
- Main data flows as numbered paths, e.g. `POST /claims → ClaimService.submit → claims table → enqueue adjudicate_claim → FraudScorer (pandas) → payout task → payments table`.
- External systems: DB, Redis, broker, S3, payment provider, email.
- Where transactions begin and end; where sessions are created.

### `invariants.md`
Rules the code must keep, stated as testable sentences, each with the file that enforces it.
Examples: "A claim is paid at most once", "Payout amount = approved amount − deductible,
rounded half-up to cents", "Every query on claims is filtered by tenant_id",
"Deadlines are computed in the policy's time zone". Mark invariants the PR touches with ⚠.

### `spec-claims.md`
Every requirement in `SPEC.md` as a numbered list with its location, and for each: where
the code implements it (file:line) or `NOT FOUND`.

### `hotspots.md`
Ranked list of places most likely to hide planted bugs: money math, state transitions,
retries, auth checks, anything touched by 3+ commits, functions changed in one file whose
callers live in another, places where a test was changed together with the code.
For each hotspot list every file involved — `review-cross-file` agents are spawned from
this list.

### `commit-story.md`
One line per commit: sha, message, what it actually changes, and ⚠ where the two differ.

Return ≤150 words: package count, number of invariants (⚠ count), spec claims not found,
top 5 hotspots.
