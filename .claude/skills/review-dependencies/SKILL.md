---
name: review-dependencies
description: Dependency and supply-chain specialist subagent for the Python review challenge — unpinned or vulnerable packages, lockfile drift, typosquats, abandoned libraries, and version changes that alter behaviour (pydantic, SQLAlchemy, pandas, Celery majors). Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-dependencies

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `DEP`.

Do not install anything and do not fetch packages from the network. Work from the
dependency files and lockfiles in the repo. Run `pip-audit` only if it is already
installed and can run offline against the lockfile.

## Checklist

- New dependencies in the PR: needed? Name spelled correctly (typosquats like
  `requets`, `python-dateutils`)? Well known and maintained?
- Unpinned or loosely pinned production dependencies (`>=` with no upper bound)
- `pyproject.toml` and lockfile out of sync; dependency added to code but not declared
- Major version bumps that change semantics — read the changed code for compatibility:
  - pydantic v1 → v2 (validators, coercion, `.dict()` → `.model_dump()`)
  - SQLAlchemy 1.x → 2.0 (`Query` API, autocommit removal, `select()` style)
  - pandas 1.x → 2.x (copy-on-write, dtype inference)
  - Celery 4 → 5 (settings names)
- Known-vulnerable versions you are confident about (e.g. old PyYAML, old Jinja2,
  old `requests`/`urllib3`) — state the version and why; if unsure, mark confidence ≤0.5
- Dev-only packages (pytest, ipdb) in production dependencies; `ipdb.set_trace()` left in code
- Git or URL dependencies without a pinned commit
