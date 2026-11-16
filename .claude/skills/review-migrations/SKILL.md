---
name: review-migrations
description: Schema-migration specialist subagent for the Python review challenge — Alembic migrations that lock large tables, lose data, can't be rolled back, or don't match the models. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-migrations

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `MIG`.

Assume production Postgres with tens of millions of rows in `claims`, `payments` and
`claim_events`, and zero-downtime deploys where old and new app versions run side by side.

## Checklist

- **Locking:** `ALTER TABLE` that rewrites the table (type change, `NOT NULL` with default
  on old Postgres, adding a volatile default); `CREATE INDEX` without `CONCURRENTLY`
  (and `CONCURRENTLY` inside a transaction block, which fails)
- **Data loss:** dropping or renaming columns still read by the old app version;
  type narrowing (`Numeric(12,2)` → `Numeric(10,2)`, `text` → `varchar(50)`); data migration
  that overwrites values
- **Reversibility:** `downgrade()` missing, `pass`, or not restoring data
- **Ordering:** `down_revision` chain broken or branching; migration depends on a model
  import that will change later (use table definitions inside the migration)
- **Model drift:** migration doesn't match the SQLAlchemy model (nullable, defaults,
  indexes, constraints); autogenerate artefacts left in
- **Data backfills:** done in one giant transaction; not batched; not idempotent if re-run
- **Constraints:** adding a unique or foreign key constraint that existing data violates;
  `NOT VALID` + `VALIDATE` not used
- **Enums:** Postgres enum values added inside a transaction, or removed

For each finding, state what happens during deploy: lock duration estimate, which
queries block, and what the old app version sees.
