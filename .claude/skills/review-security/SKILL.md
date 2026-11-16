---
name: review-security
description: Security specialist subagent for the Python review challenge — injection, unsafe deserialization, authn/authz, tenant isolation, secrets, SSRF, path traversal, crypto misuse in a FastAPI + SQLAlchemy + Celery claims engine. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-security

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `SEC`.

Think like an attacker with three profiles: an anonymous internet user, a logged-in
policyholder of tenant A trying to reach tenant B, and a malicious file uploaded as a
claim attachment. For every entry point in `system-map.md`, ask what each profile can do.

## Checklist

**Injection and deserialization**
- `pickle.loads`, `marshal`, `shelve`, `yaml.load` without `SafeLoader`, `jsonpickle`, `eval`/`exec`
- Celery serializer set to `pickle` or accepting it (`accept_content`)
- Raw SQL via f-strings / `%` / `.format` / `text()` with concatenation; `order_by` from user input
- `subprocess` with `shell=True` or user-built args; `os.system`
- Template rendering of user input (Jinja2 without autoescape)

**AuthN / AuthZ / tenancy**
- Every router: is the auth dependency actually applied (router-level vs route-level)?
- Object-level checks: loading by id without checking `tenant_id` / owner (IDOR)
- JWT: algorithm pinned? `verify=False`, `options={"verify_signature": False}`, expiry checked, audience checked
- Role checks done on the client-supplied field instead of the token
- Admin endpoints reachable through a different router prefix

**Data exposure**
- Pydantic response models returning internal fields (SSN, bank details, hashed passwords)
- Logs printing tokens, PII or full request bodies
- Error responses leaking stack traces or SQL

**Files and network**
- Attachment paths built from user filenames (path traversal, `..`, absolute paths)
- Zip extraction without path checks (zip slip); unbounded upload size
- Outbound HTTP to user-supplied URLs (SSRF) — webhook callbacks, document fetch
- `requests` with `verify=False`

**Secrets and crypto**
- Hard-coded keys, default secrets in settings, secrets in `docker-compose.yml` or CI
- `random` used for tokens instead of `secrets`; MD5/SHA1 for passwords; non-constant-time comparison of signatures (`==` on HMAC)

**Celery / Redis**
- Task arguments trusted blindly (amounts, tenant ids coming from the message)
- Redis keys not namespaced by tenant

For every finding the `failure_scenario` must describe the attacker, the request and
what they get. Run `bandit -r` on scope if available and triage its output.
