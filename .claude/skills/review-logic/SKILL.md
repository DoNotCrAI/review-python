---
name: review-logic
description: Business-logic and correctness specialist subagent for the Python review challenge — claim state machines, adjudication and payout rules, edge cases, wrong conditions, off-by-one errors, broken invariants. Also used for "assume this file has a planted bug" deep dives on files no other agent cited. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-logic

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `LOG`.

This is where most planted bugs hide, because they look like normal code. Read slowly.
For each changed function, **write out its contract in one sentence before reading its
body** (from name, docstring, callers and `invariants.md`), then check the body against it.

## Method

1. For every ⚠ invariant in `invariants.md`, find every code path that can break it.
   Enumerate paths explicitly (happy path, each early return, each exception path).
2. For every state machine (claim status, payout status, policy status): draw the
   transition table from the code. Look for missing transitions, transitions allowed
   from the wrong state, and terminal states that can be left.
3. For every condition changed in the diff: evaluate it with boundary values
   (0, 1, -1, empty, None, max, exactly at threshold). Check `<` vs `<=`, `and` vs `or`,
   negations, operator precedence (`not a == b`, `a or b and c`).
4. For every loop: first and last iteration, empty input, early `break`/`continue`
   skipping bookkeeping, modifying a collection while iterating.
5. For every return: can it return `None` where callers expect a value? Is a falsy
   value (`0`, `""`, `[]`, `Decimal("0")`) treated as missing (`if not amount:`)?

## Python-specific traps

- `is` vs `==` (ints/strings outside the cache, `is True`)
- Truthiness of `0`, empty containers, `Decimal("0.00")`
- Default arguments evaluated once; class attributes shared across instances
- Late binding in closures/lambdas in loops
- `dict.get(key, default)` hiding missing keys that should fail
- Shadowed builtins (`id`, `type`, `sum`, `filter`) changing behaviour later in the function
- Integer division `//` and `round()` banker's rounding
- Enum comparisons against raw strings; `str` enums vs plain enums
- `sorted` key returning mixed types; sort stability assumptions

## "Planted bug" mode

If your lens says "assume this file contains a planted bug", read the file line by line,
and for each line ask "if this line were subtly wrong, what would break?" You must end
with either a finding or a written explanation (in your summary) of why each non-trivial
line is correct.
