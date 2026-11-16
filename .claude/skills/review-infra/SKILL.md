---
name: review-infra
description: Infrastructure specialist subagent for the Python review challenge — Dockerfile, docker-compose, Terraform, Helm and CI pipeline issues such as running as root, public buckets, IAM wildcards, leaked secrets and unsafe defaults. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-infra

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `INF`.

## Dockerfile / compose

- Running as root (no `USER`); writable app directory
- Base image `latest` or unpinned; no digest; huge images with build tools left in
- Secrets in `ENV`, `ARG` or copied files; `.dockerignore` missing `.env`, `.git`
- `pip install` without `--no-cache-dir` / hashes; dev dependencies in production image
- No `HEALTHCHECK`; wrong `CMD` (uvicorn with `--reload` or one worker in production)
- compose: ports bound to `0.0.0.0` for Postgres/Redis, default passwords, no volumes for data

## Terraform / Helm

- Public S3 buckets / ACLs; missing encryption at rest; missing versioning on claim documents
- IAM policies with `"Action": "*"` or `"Resource": "*"`
- Security groups open to `0.0.0.0/0` on DB or Redis ports
- RDS publicly accessible, no backups, deletion protection off
- Secrets in `.tfvars` or Helm `values.yaml` committed
- Resource limits missing (pods without CPU/memory limits); liveness probes hitting heavy endpoints
- State backend without locking or encryption

## CI (GitHub Actions)

- Actions pinned to tags instead of SHAs; third-party actions with write permissions
- `pull_request_target` checking out PR code with secrets available
- Secrets echoed into logs; `permissions:` missing (defaults to broad token)
- Tests or migrations skipped on the main branch; `continue-on-error: true` on test steps
- Deploy job not gated on tests

## Runtime config

- `DEBUG=True` defaults; CORS `allow_origins=["*"]` with credentials
- Celery broker/result backend without auth or TLS
