#!/usr/bin/env python3
"""Merge and cluster finder outputs for the review-challenge orchestrator.

Usage: python3 merge_findings.py RUN_DIR [--slack N]

Reads RUN_DIR/findings/*.json and RUN_DIR/rounds/*/findings.json, drops findings
that break the schema's hard rules, clusters the rest by overlapping primary
location, and writes RUN_DIR/candidates.json plus RUN_DIR/merge-report.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SEVERITY_ORDER = ["critical", "high", "medium", "low", "nit"]
REQUIRED = ["id", "title", "severity", "locations", "claim", "failure_scenario"]


def load_findings(run: Path) -> tuple[list[dict], list[str]]:
    files = sorted(run.glob("findings/*.json")) + sorted(run.glob("rounds/*/findings.json"))
    findings, problems = [], []
    for path in files:
        try:
            data = json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            problems.append(f"{path.relative_to(run)}: invalid JSON ({exc})")
            continue
        if not isinstance(data, list):
            problems.append(f"{path.relative_to(run)}: top level is not an array")
            continue
        for item in data:
            item.setdefault("source_file", str(path.relative_to(run)))
            findings.append(item)
    return findings, problems


def validate(f: dict) -> str | None:
    missing = [k for k in REQUIRED if not f.get(k)]
    if missing:
        return f"missing {', '.join(missing)}"
    if f["severity"] not in SEVERITY_ORDER:
        return f"unknown severity {f['severity']!r}"
    if not any(loc.get("role", "primary") == "primary" for loc in f["locations"]):
        return "no primary location"
    if len(str(f["failure_scenario"]).strip()) < 20:
        return "failure_scenario too vague"
    return None


def primary(f: dict) -> dict:
    return next(loc for loc in f["locations"] if loc.get("role", "primary") == "primary")


def overlaps(a: dict, b: dict, slack: int) -> bool:
    if a.get("file") != b.get("file"):
        return False
    a0, a1 = a.get("line_start", 0), a.get("line_end", a.get("line_start", 0))
    b0, b1 = b.get("line_start", 0), b.get("line_end", b.get("line_start", 0))
    return a0 - slack <= b1 and b0 - slack <= a1


def cluster(findings: list[dict], slack: int) -> list[list[dict]]:
    clusters: list[list[dict]] = []
    for f in sorted(findings, key=lambda x: (primary(x).get("file", ""), primary(x).get("line_start", 0))):
        p = primary(f)
        for c in clusters:
            if any(overlaps(p, primary(m), slack) for m in c):
                c.append(f)
                break
        else:
            clusters.append([f])
    return clusters


def summarize(idx: int, members: list[dict]) -> dict:
    sev = min((m["severity"] for m in members), key=SEVERITY_ORDER.index)
    files = sorted({loc.get("file") for m in members for loc in m["locations"] if loc.get("file")})
    agents = sorted({m.get("agent", "?") for m in members})
    categories = sorted({m.get("category", "?") for m in members})
    return {
        "cluster_id": f"C-{idx:03d}",
        "max_severity": sev,
        "files": files,
        "agents": agents,
        "categories": categories,
        "agreement": len(agents),
        "needs_two_verifiers": sev in ("critical", "high"),
        "members": members,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("--slack", type=int, default=3, help="line distance that still counts as overlap")
    args = parser.parse_args()

    if not args.run.is_dir():
        print(f"not a directory: {args.run}", file=sys.stderr)
        return 2

    findings, problems = load_findings(args.run)
    valid, rejected = [], []
    for f in findings:
        reason = validate(f)
        (rejected if reason else valid).append((f, reason))
    valid_findings = [f for f, _ in valid]

    clusters = [summarize(i + 1, c) for i, c in enumerate(cluster(valid_findings, args.slack))]
    clusters.sort(key=lambda c: (SEVERITY_ORDER.index(c["max_severity"]), -c["agreement"]))
    for i, c in enumerate(clusters, 1):
        c["cluster_id"] = f"C-{i:03d}"

    (args.run / "candidates.json").write_text(json.dumps(clusters, indent=2))

    counts = {s: sum(1 for c in clusters if c["max_severity"] == s) for s in SEVERITY_ORDER}
    lines = [
        "# Merge report",
        f"- Findings read: {len(findings)}; valid: {len(valid_findings)}; rejected: {len(rejected)}",
        f"- Clusters: {len(clusters)} ({', '.join(f'{k} {v}' for k, v in counts.items())})",
        "",
        "## Rejected findings",
        *[f"- {f.get('id', '?')} ({f.get('source_file')}): {r}" for f, r in rejected],
        "",
        "## File problems",
        *[f"- {p}" for p in problems],
        "",
        "## Single-agent clusters (only one skill saw it — verify carefully)",
        *[f"- {c['cluster_id']} {c['max_severity']} {c['files'][0]} — {c['members'][0]['title']}"
          for c in clusters if c["agreement"] == 1],
    ]
    (args.run / "merge-report.md").write_text("\n".join(lines) + "\n")
    print(lines[1])
    print(lines[2])
    return 0


if __name__ == "__main__":
    sys.exit(main())
