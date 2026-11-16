---
name: review-error-handling
description: Error-handling and reliability specialist subagent for the Python review challenge — swallowed exceptions, wrong retry behaviour, partial failures, cleanup on error paths, logging and observability gaps. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-error-handling

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `ERR`.

For each changed function, list what can fail (DB, network, parsing, validation, external
provider) and trace what happens next: who catches it, what state is left behind, what
the caller and the user see, and what gets logged.

## Checklist

- `except Exception:` / bare `except:` swallowing errors (including `KeyboardInterrupt`,
  `SystemExit`, `CancelledError` for bare `except`)
- `except` that logs and continues where it must abort (payout continues after a failed debit)
- Re-raising without `from` and losing the cause; `raise e` resetting context
- `finally` blocks with `return` that swallow exceptions
- Partial failure: step 2 of 3 fails, steps 1's effects not undone (no compensation, no transaction)
- Retries on non-idempotent operations; retries on permanent errors (400, validation)
- Timeouts missing on HTTP clients (`requests` default is no timeout), DB statements, locks
- External provider errors mapped to the wrong status (provider 5xx → our 400)
- Resource cleanup on error: files, sessions, temp dirs not using context managers
- Logging: errors logged without context (claim id, tenant), logged twice, logged at the
  wrong level, or PII in logs (cross-check with security)
- Metrics / alerts: failure paths with no signal at all (silent data loss)
- `assert` used for runtime validation (stripped with `python -O`)
