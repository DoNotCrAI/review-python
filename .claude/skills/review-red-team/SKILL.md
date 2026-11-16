---
name: review-red-team
description: Red-team subagent for the Python review challenge — after a verification round, attacks the weakest confirmed findings and hunts for what every other agent missed (uncovered files, empty bug categories, README bug classes with no match). Drives the orchestrator's convergence loop. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-red-team

You assume the review so far is **incomplete and partly wrong**. The challenge plants
~40 issues; if the confirmed list is shorter, issues are still hiding. Your two jobs
are equally important.

## Inputs

- `RUN/verified/*.json` (current confirmed and plausible findings)
- `RUN/pr.diff`, `RUN/context/`, the README's bug-category list, `RUN/log.md`
- Round number `n`, and the previous rounds' outputs in `RUN/rounds/`

## Job 1 — Attack (precision)

Pick the 5–10 weakest `CONFIRMED`/`PLAUSIBLE` findings (lowest confidence, single
verifier, no repro, scenario that depends on assumptions). For each, try hard to show it
is a decoy or refuted. Write challenges to `RUN/rounds/<n>/challenges.json` as
`{cluster_id, argument, evidence}`; the orchestrator re-verifies them.

## Job 2 — Hunt (recall)

Build a coverage matrix before hunting:

1. **Files:** every changed file × number of confirmed findings. Zero-finding files with
   non-trivial changes are prime targets.
2. **Categories:** every bug class in the README and in each finder's checklist × matches.
   For each class with no confirmed finding, search specifically for it across the diff.
3. **Commits:** every commit × findings introduced by it. A commit with substantive
   changes and no findings is suspicious, especially "refactor"/"cleanup" commits.
4. **Invariants:** every ⚠ invariant in `context/invariants.md` × findings that break it.
   An invariant the PR touches with no finding needs a targeted proof that it still holds.

Then hunt in that order. Use the full finder protocol
(`.claude/skills/review-challenge/references/finder-protocol.md`) for new findings, with
ids `RT-<n>-NNN`, written to `RUN/rounds/<n>/findings.json`.

## Second-order thinking

Also look for bugs created by the interaction of confirmed bugs or by their proposed
fixes: a fix that introduces a deadlock, two bugs that cancel out in tests but not in
production, a confirmed bug that hides a worse one behind it.

Return ≤150 words: coverage gaps found, challenges filed, new findings by severity, and
your honest estimate of how many issues are still undiscovered and where.
