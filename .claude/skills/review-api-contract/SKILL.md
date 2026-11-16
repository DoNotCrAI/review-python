---
name: review-api-contract
description: API contract specialist subagent for the Python review challenge — FastAPI routes, pydantic request/response models, validation, status codes, pagination, idempotency keys, backward compatibility and webhook contracts. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-api-contract

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `API`.

Read each changed route as a client would. For each, write the contract (method, path,
auth, request schema, response schema, status codes, idempotency) and compare with the
code, `SPEC.md` and the previous version at tag `base` (`git show base:<path>`).

## Checklist

- **Breaking changes:** renamed or removed fields, changed types, new required fields,
  changed enum values, changed URL paths — without versioning
- **Validation:** pydantic models too loose (`extra="allow"`, `Any`, `dict`), missing
  bounds (negative amounts, huge page sizes), strings without length limits, `Optional`
  fields treated as required in code
- **Pydantic v1 vs v2 behaviour:** `validator` vs `field_validator`, `orm_mode` vs
  `from_attributes`, coercion differences (`"1"` → `1`), `model_dump` vs `dict`
- **Status codes:** 200 on failure, 500 on validation errors, 404 vs 403 leaking existence,
  201 without `Location`, 204 with a body
- **Error format:** inconsistent error bodies; `HTTPException` detail leaking internals
- **Pagination:** no max limit, offset pagination over mutable data, cursor off-by-one,
  unstable sort order
- **Idempotency:** POST endpoints that create payments without idempotency keys;
  webhook handlers not deduplicated by event id
- **Response models:** route returns ORM objects without `response_model` (leaks fields,
  triggers lazy loads); `response_model_exclude_none` hiding meaningful zeros
- **Dependencies:** `Depends` order, dependency overrides in tests masking real behaviour
- **Background tasks:** FastAPI `BackgroundTasks` doing critical work that is lost on crash
