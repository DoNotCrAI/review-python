# Findings schema

Every finder writes one JSON file: an array of finding objects. No prose outside the JSON.

```json
[
  {
    "id": "SEC-A-001",
    "agent": "review-security",
    "pass": "A",
    "title": "Claim attachments loaded with yaml.load (arbitrary object construction)",
    "category": "security/deserialization",
    "severity": "critical",
    "confidence": 0.85,
    "locations": [
      {"file": "claims/attachments/parser.py", "line_start": 42, "line_end": 47, "role": "primary"},
      {"file": "claims/api/upload.py", "line_start": 88, "line_end": 90, "role": "related"}
    ],
    "evidence": [
      {"file": "claims/attachments/parser.py", "line": 44, "code": "meta = yaml.load(raw)"}
    ],
    "claim": "Uploaded YAML metadata is parsed with the full loader.",
    "failure_scenario": "Attacker uploads metadata containing !!python/object/apply:os.system [...] → code runs in the API worker.",
    "reproduction": "optional: a pytest test or shell command that demonstrates it",
    "fix": "Use yaml.safe_load and validate with a pydantic model.",
    "decoy_check": "Why this might actually be correct, and why that was ruled out.",
    "spec_refs": ["SPEC.md §4.2"],
    "introduced_by": "commit sha or 'base' if pre-existing"
  }
]
```

## Field rules

- `id`: `<AREA>-<PASS>-<NNN>`. Areas: SEC, LOG, CON, DB, MIG, NUM, PD, API, ERR, PERF, TST, LINT, INF, DEP, SPEC, XF, RT.
- `severity`: `critical | high | medium | low | nit` — see severity-rubric.md.
- `confidence`: 0–1. Below 0.3, do not report it; put it in your summary instead.
- `locations`: at least one `primary`. Line numbers refer to the PR version of the file.
- `evidence.code`: copied exactly from the file, one or few lines.
- `failure_scenario`: concrete. "Could be a problem" is rejected at merge.
- `decoy_check`: required. Write down the strongest argument that the code is correct.
- `introduced_by`: a commit sha from the PR, or `base` if the bug predates the PR
  (still report it, but the judge ranks PR-introduced bugs first).

## Verifier output (`verified/<cluster-id>.json`)

```json
{
  "cluster_id": "C-017",
  "verdict": "CONFIRMED | PLAUSIBLE | REFUTED | DECOY | DUPLICATE-OF C-003",
  "severity": "high",
  "reasoning": "...",
  "proof": "test code, trace, or exact execution path",
  "fix_review": "is the proposed fix correct and minimal? better fix if not",
  "verifier": "review-verify #1"
}
```
