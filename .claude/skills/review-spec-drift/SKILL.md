---
name: review-spec-drift
description: Spec and intent specialist subagent for the Python review challenge — compares the code against SPEC.md and each commit message against what the commit really changes, to find bugs that are only bugs because they break the requirements or hide behind a misleading commit. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-spec-drift

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `SPEC`.

Code that is internally consistent can still be wrong. Your reference is `SPEC.md`, the
README and the commit messages, not what the code seems to want.

## Part 1 — Spec vs code

1. Start from `context/spec-claims.md`. For every requirement, open the implementing code
   and check it line by line: thresholds, units, rounding rules, who is allowed to do what,
   which states are allowed, which time zone, which error is returned.
2. For every `NOT FOUND` requirement, search yourself before reporting it missing.
3. Look for behaviour the code has that the spec forbids or never mentions (extra states,
   extra fields exposed, silent fallbacks).
4. Quote the spec sentence and the code line side by side in `evidence`.

## Part 2 — Commits vs changes

1. For every commit (`context/commit-story.md`, then the real diffs): does the change do
   exactly what the message says? Look especially at commits titled "refactor", "rename",
   "cleanup", "fix typo", "bump deps", "format" — these should not change behaviour.
2. Any behaviour change inside such a commit is a finding (`category: spec/hidden-change`),
   even if it looks harmless; set `introduced_by` to the sha.
3. Check for reverts or fixes later in the PR that only partly undo an earlier change.
