---
name: review-challenge
description: Orchestrate an exhaustive, multi-agent code review of the review-python challenge (insurance claims engine — FastAPI, SQLAlchemy, Celery, pandas). Spawns many specialist subagents (security, logic, concurrency, database, migrations, numerics/time, pandas, API contract, error handling, performance, tests, lint, infra, dependencies, spec drift, cross-file), verifies every finding with independent skeptics, runs red-team rounds until findings converge, and produces a ranked, evidence-backed review. Use when asked to review the challenge PR, run the review challenge.
argument-hint: "[base_ref..pr_ref | path] [--passes N] [--max-rounds N]"
---

# review-challenge (Python) — orchestrator

You are the **orchestrator**. You do not hunt for bugs yourself. Your job is to plan the
review, spawn specialist subagents, keep their outputs organised on disk, force every
claim through independent verification, and push the system until no new real findings
appear. Spend your own thinking on coordination, coverage and judgement, and keep your
context lean: agents write details to files and return short summaries.

The target is deliberately massive (15–40k line codebase, 3–6k line PR, ~40 planted
issues, plus decoys that look wrong but are correct). Assume the first pass misses
at least a third of the issues and that a quarter of first-pass findings are wrong.
Design every phase around that assumption.

## Hard rules

1. **Stay inside the challenge.** Agents read this repository (and its history back to tag
   `base`), `SPEC.md` and `RUN/` only; never `CHALLENGE.md`. They do not
   search the web or other folders for this codebase or reviews of it.
2. **Every finding needs evidence**: file and line, quoted code, and a concrete failure
   scenario (inputs/state → wrong output, crash, leak or exploit). Claims without a
   scenario are discarded at merge.
3. **Nothing reaches the report unverified.** A finding is reported only with verdict
   `CONFIRMED` or `PLAUSIBLE` from `review-verify`.
4. **Decoys cost points.** A false positive is worse than a miss of a `nit`. When in doubt
   between `PLAUSIBLE` and `REFUTED`, require one more independent verifier.
5. **Maximum thinking.** Spawn every subagent with `model: "opus"` and `effort: "max"`,
   and put the word `ultrathink` in every prompt. The user explicitly asked for the
   review to push the models to their limit; this overrides cost-saving defaults.

## Arguments

- Target: a git range `base_ref..pr_ref`. Default: `base..feature/claims-v2` in this
  repository (the challenge folder is the repository; tag `base` is the code before the PR).
- `--passes N` (default 2): independent runs per specialist, each with a different lens.
- `--max-rounds N` (default 3): red-team → verify loops before stopping.

## Run workspace

Create `RUN=.review/runs/<YYYYMMDD-HHMMSS>/` and inside it:

```
manifest.md            # target, diff stats, changed files, module list
context/               # recon outputs shared with every agent
findings/<agent>-<pass>.json
candidates.json        # merged + clustered (scripts/merge_findings.py)
verified/<cluster-id>.json
rounds/<n>/            # red-team rounds
final/findings.json
final/REVIEW.md
log.md                 # one line per phase: what ran, how many agents, counts
```

Schema for every findings file: [references/findings-schema.md](references/findings-schema.md).
Severity scale: [references/severity-rubric.md](references/severity-rubric.md).
Who does what: [references/agent-roster.md](references/agent-roster.md).

## Phase 0 — Setup (you, no subagents)

1. Resolve the target. Produce the full diff into `$RUN/pr.diff` and stats with
   `git diff --stat` (or count lines yourself). For whole files before the PR use
   `git show base:<path>`; for the whole tree, `git worktree add $RUN/base base`.
2. List changed files grouped by top-level package, plus non-Python files (Dockerfile,
   Terraform, CI, migrations, `SPEC.md`). Write `manifest.md`.
3. Decide sharding: if the diff is over ~1,500 lines, split each specialist's scope into
   shards of related packages (≤1,500 diff lines each) so no agent skims.
4. Check tooling (`ruff`, `mypy`, `bandit`, `pip-audit`, `pytest`) and note what exists in
   `manifest.md`; specialists use real tools when present and reason without them otherwise.

## Phase 1 — Recon (1–3 agents)

Spawn `review-recon` (one per shard if sharded). It writes:
`context/system-map.md`, `context/invariants.md`, `context/spec-claims.md`,
`context/hotspots.md`, `context/commit-story.md`. Read only `hotspots.md` and the
first 40 lines of each other file yourself. Every later agent gets these paths.

## Phase 2 — Specialist fan-out (the big wave)

Spawn every finder skill below, `--passes` times each, **in parallel in one message**
(waves of up to ~10 agents if the runtime limits concurrency). Give pass A and pass B
different lenses so they don't converge on the same reading:

- **Lens A — forward:** read the diff file by file, top-down, following calls outward.
- **Lens B — backward:** start from sinks (DB writes, money movement, external calls,
  responses, task enqueues) and trace back to sources.
- **Lens C (if passes ≥3) — commit-by-commit:** read each commit in order and ask what
  its message claims versus what it actually changes.

Finder skills: `review-security`, `review-logic`, `review-concurrency`, `review-database`,
`review-migrations`, `review-numerics-time`, `review-pandas`, `review-api-contract`,
`review-error-handling`, `review-performance`, `review-tests`, `review-lint`,
`review-infra`, `review-dependencies`, `review-spec-drift`.

Prompt template for every finder (fill the brackets):

```
ultrathink. Invoke the Skill tool with skill "<skill-name>" and follow it exactly.
RUN=<run dir>. TARGET diff: <RUN>/pr.diff. Scope: <shard / all>. Lens: <A|B|C + one line>.
Context: <RUN>/context/*.md. Write findings to <RUN>/findings/<skill>-<pass>.json
using .claude/skills/review-challenge/references/findings-schema.md.
Read only this repository (git history included), SPEC.md and RUN/. Never read CHALLENGE.md.
Return only: number of findings by severity, and the 3 you are least sure about.
```

Agent call settings: `subagent_type: "general-purpose"`, `model: "opus"`, `effort: "max"`,
a 3–5 word `description` such as "Security pass A shard 2".

## Phase 3 — Cross-file hunt

After the wave, run `python3 .claude/skills/review-challenge/scripts/merge_findings.py $RUN`
to build `candidates.json`. Then spawn `review-cross-file` agents — one per entry in
`context/hotspots.md` that links two or more modules, plus one per pair of clusters
that touch the same symbol from different files. These look specifically for defects
that only exist when two or more files are read together. Re-run the merge script.

## Phase 4 — Verification

For every candidate cluster spawn `review-verify` (batch 3–5 low/nit clusters per agent;
one cluster per agent for medium and above). Verifiers get the cluster JSON and the
code, **not** the finder's reasoning beyond the claim, so they judge independently.

- `critical` and `high` clusters get **two** independent verifiers.
- If two verifiers disagree, spawn a third as tie-breaker with both write-ups and ask
  it to argue each side before deciding (a short debate, not a vote count).
- Verdicts: `CONFIRMED`, `PLAUSIBLE`, `REFUTED`, `DECOY` (looks wrong, is correct),
  `DUPLICATE-OF <id>`. Results go to `verified/<cluster-id>.json`.

## Phase 5 — Red-team rounds (convergence loop)

Round n = 1..`--max-rounds`:

1. Spawn `review-red-team` with the confirmed list, the diff and the context. It (a)
   attacks the weakest confirmed findings, and (b) hunts areas with no findings,
   categories with few findings, and every bug class listed in the README that has no
   match yet.
2. Merge its new findings and send them through Phase 4.
3. Stop when a round produces zero new `CONFIRMED` findings, or the round limit is hit.
   Record per-round counts in `log.md`.

Also compare finder coverage: any changed file that no finder cited at all gets a
dedicated `review-logic` agent with lens "assume this file contains a planted bug".

## Phase 6 — Judgement and report

Spawn `review-judge` with every verified file. It deduplicates, calibrates severity
against the rubric, ranks, and writes `final/findings.json` and `final/REVIEW.md`.
Read `final/REVIEW.md` yourself and sanity-check: every item has a location, a
scenario and a fix; no `REFUTED` or `DECOY` item slipped in; criticals are first.

## Reporting back to the user

Finish with: run directory, agents spawned per phase, findings per severity, red-team
rounds run and whether they converged, and the top 5 findings.
Be explicit about anything skipped — missing tools, shards not covered, agents that failed.
