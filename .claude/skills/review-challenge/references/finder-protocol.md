# Finder protocol (read this first — every finder skill follows it)

You are one specialist among many. Other agents cover other areas; stay in yours, but
if you trip over something serious outside your area, report it with `category`
prefixed `other/` so it isn't lost.

## Inputs (from your prompt)

- `RUN` — run directory. `RUN/pr.diff` is the full PR diff.
- `Scope` — the files or packages you own (or "all").
- `Lens` — A forward, B backward from sinks, C commit-by-commit.
- Context files in `RUN/context/`: system-map, invariants, spec-claims, hotspots, commit-story.

## Rules

1. **Read only this repository (history included), `SPEC.md` and `RUN/`.** Never `CHALLENGE.md`;
   no web searches about this codebase.
2. Read the context files before the diff. Note the invariants that touch your area.
3. **Read the real files, not only the diff.** A diff hunk hides the function it sits in,
   its callers and its tests. For every changed function in scope, open the whole
   function, its callers (grep the symbol) and the test that covers it.
4. Work in two sweeps:
   - **Sweep 1 — enumerate**: walk your checklist against every file in scope and write
     down every suspicion, however weak, in a scratch list (`RUN/scratch/<skill>-<pass>.md`).
   - **Sweep 2 — prove**: for each suspicion, build the concrete failure scenario. Trace
     the exact path: input → function → line → wrong effect. If you cannot build one,
     drop it or lower confidence. Write down the strongest argument that the code is
     correct (`decoy_check`) — this challenge plants code that looks wrong but isn't.
5. Use real tools when they exist (`ruff`, `mypy`, `bandit`, `pytest`, `pip-audit`),
   but treat their output as leads, not findings. Tool noise is not a finding.
6. If writing a small failing test would prove a finding, write it under
   `RUN/repro/<id>_test.py` and run it if the environment allows. Never edit tracked files.
7. Prefer depth over breadth: 8 proven findings beat 30 guesses. But do finish the
   checklist — an unchecked item is a silent miss.

## Output

- Findings: `RUN/findings/<skill>-<pass>.json`, schema in `findings-schema.md`.
  Write `[]` if you found nothing; never skip the file.
- Return to the orchestrator in ≤120 words: counts by severity, checklist items you
  could not complete and why, and the 3 findings you are least sure about.
