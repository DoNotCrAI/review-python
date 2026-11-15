# claims-engine

Claims intake, adjudication and payout service used by our insurance tenants.

## Components

| Component | Where | What it does |
|---|---|---|
| API | `src/claims_engine/api` | FastAPI app: claims, policies, payouts, admin |
| Services | `src/claims_engine/services` | Business rules: coverage, deductible, adjudication, payouts |
| Workers | `src/claims_engine/workers` | Celery tasks: adjudication, payments, notifications |
| Data | `src/claims_engine/models`, `migrations/` | SQLAlchemy 2.0 models, Alembic migrations |
| Infra | `Dockerfile`, `docker-compose.yml`, `terraform/`, `.github/` | Runtime and deployment |

## Running locally

```bash
cp .env.example .env
docker compose up -d postgres redis
pip install -e ".[dev]"
alembic upgrade head
uvicorn claims_engine.api.main:app --reload
celery -A claims_engine.workers.celery_app worker -l info
```

## Tests

```bash
pytest                                   # SQLite-backed unit tests
TEST_DATABASE_URL=postgresql+psycopg://claims:claims@localhost:5432/claims_test pytest -m postgres
```

## Conventions

- Money is always `Decimal`, quantized to cents with `ROUND_HALF_UP` (`core/money.py`).
- All timestamps are timezone-aware UTC in the database. Business dates (incident date,
  filing deadline) are evaluated in the **policy's** time zone.
- Every repository query is scoped by `tenant_id`.
- State changes on claims go through `services/state_machine.py`.
- Celery tasks must be idempotent; payments use the provider's idempotency key.
