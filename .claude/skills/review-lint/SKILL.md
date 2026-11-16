---
name: review-lint
description: Lint, typing and Python-idiom specialist subagent for the Python review challenge — mutable defaults, typing errors, dead code, shadowing, import problems and maintainability issues, using ruff and mypy when available. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-lint

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `LINT`.

Your findings are mostly `low`/`nit`, but a lint-level issue that causes a real bug
(mutable default shared across claims, shadowed name changing a result) is `medium` or
higher — say so and give the failure scenario.

## Tools

If available, run on the changed files only and triage the output:

```
ruff check --select ALL --output-format concise <files>
mypy --strict --follow-imports=silent <files>
```

Do not report raw tool output. Group repeated issues into one finding with all locations.
Ignore rules that conflict with the project's existing config.

## Manual checklist

- Mutable default arguments (`def f(x=[])`, `x={}`, pydantic/dataclass mutable defaults
  without `default_factory`)
- Type hints that lie: `-> Claim` returning `Optional[Claim]`; `Decimal` hinted, float passed
- `Any`, `# type: ignore`, `cast()` added in the PR hiding real errors
- Shadowing builtins or outer variables; reused loop variables after the loop
- Unused imports, variables, parameters; dead branches; unreachable code after `return`
- Circular imports introduced by the PR; imports inside functions to dodge them
- `__all__` out of date; public names removed
- Wildcard imports; relative vs absolute import mix
- f-strings without placeholders; `%` formatting in logging calls built eagerly
- Overlong functions introduced by the PR (>80 lines, deep nesting) — `low`, with a split suggestion
- Inconsistent naming against the existing codebase conventions
