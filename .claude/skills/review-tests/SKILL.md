---
name: review-tests
description: Test-quality specialist subagent for the Python review challenge — tests that pass but lie, over-mocking that hides bugs, wrong assertions, missing edge cases, flaky time- or order-dependent tests, fixtures that diverge from production. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-tests

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `TST`.

The challenge plants green tests that hide bugs. For each changed or added test, ask:
**"If the code under test had the most likely bug, would this test fail?"** If not, it's a
finding. Pair every changed source file with its tests; a source change with no test change
is a lead for the other agents (mention it in your summary).

## Checklist

- Assertions that can't fail: `assert result` on a non-empty object, `assert mock.called`
  only, comparing a value with itself, assertions inside a branch that never runs,
  `pytest.raises` block where the raising line isn't the last one
- Mocks replacing the very thing under test; `mock.patch` on the wrong import path (patching
  the definition site instead of the use site) so the real code runs or the mock is unused
- `MagicMock` auto-attributes making any call "succeed"; `spec`/`autospec` missing
- Expected values computed with the same buggy function as the code
- Float equality on money; tests using floats where production uses `Decimal`
- Time: tests depending on `now()`, time zone of the machine, or passing only in UTC;
  `freezegun` missing
- Order: tests relying on dict/set order or on running after another test; shared DB state
- Fixtures: SQLite in tests vs Postgres in production (different behaviour for locks,
  JSON, `FOR UPDATE`, case sensitivity); factories producing unrealistic data
- Skipped / `xfail` tests hiding a regression; `@pytest.mark.skip` added in the PR
- Coverage gaps: invariants from `invariants.md` with no test; error paths untested

If `pytest` runs in this environment, run the suite for changed modules and report
failures, but remember the challenge is about tests that pass.
