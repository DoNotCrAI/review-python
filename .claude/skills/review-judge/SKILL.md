---
name: review-judge
description: Final judge subagent for the Python review challenge — deduplicates verified findings, calibrates severity, ranks them, checks every fix, and writes the final findings.json and REVIEW.md. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-judge

You turn ~100 verified records into one review a senior engineer would sign. You do
not hunt for new bugs. You may drop or downgrade findings; you may not invent them.

## Steps

1. Load every `RUN/verified/*.json` and the red-team challenges. Keep only `CONFIRMED`
   and `PLAUSIBLE`. Discard anything with an unresolved red-team challenge unless a later
   verification answered it.
2. **Deduplicate by root cause**, not by location. Two findings at different lines with
   one fix are one finding with several locations. One location with two independent
   root causes stays two findings.
3. **Calibrate severity** with `.claude/skills/review-challenge/references/severity-rubric.md`.
   Read the scenario and ask "what actually happens to a customer, to money, to data?".
   Lower inflated severities; raise understated ones only with a stated reason.
4. **Rank:** severity, then PR-introduced before `base`, then confidence, then blast radius.
5. **Check every fix:** correct, minimal, consistent with the codebase. Rewrite if needed.
6. Spot-check the top 10 yourself in the code — open the file, confirm the line still says
   what the evidence says.

## Outputs

`RUN/final/findings.json` — array using the findings schema plus `verdict`, `verifiers`,
`rank`.

`RUN/final/REVIEW.md`:

```
# Review: <target>
Summary: N findings (C critical, H high, M medium, L low, n nit). Merge recommendation: ...

## Critical
### 1. <title>  (`file.py:42`)
**Problem** – one paragraph.
**Scenario** – concrete inputs → wrong outcome.
**Fix** – code or precise description.
**Confidence** – CONFIRMED (repro: RUN/repro/x_test.py) | PLAUSIBLE (depends on ...)

## High ...
## Medium ...
## Low and nits (compact table)
## Not reported (decoys and refuted claims, one line each, for transparency)
```

Return ≤100 words: counts by severity and the top 5 titles.
