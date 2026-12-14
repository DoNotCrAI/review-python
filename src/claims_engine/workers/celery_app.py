from __future__ import annotations

from celery import Celery

from ..core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "claims_engine",
    broker=settings.broker_url,
    backend=settings.redis_url,
    include=[
        "claims_engine.workers.tasks.adjudication",
        "claims_engine.workers.tasks.payouts",
        "claims_engine.workers.tasks.notifications",
        "claims_engine.workers.tasks.fraud",
        "claims_engine.workers.tasks.reserves",
        "claims_engine.workers.tasks.billing",
        "claims_engine.workers.tasks.privacy",
        "claims_engine.workers.tasks.sla",
        "claims_engine.workers.tasks.reinsurance",
        "claims_engine.workers.tasks.outbound",
        "claims_engine.workers.tasks.extraction",
        "claims_engine.workers.tasks.reconciliation",
        "claims_engine.workers.tasks.warehouse",
        "claims_engine.workers.tasks.fraud_rings",
        "claims_engine.workers.tasks.surveys",
        "claims_engine.workers.tasks.scheduled_reports",
    ],
)

celery_app.conf.update(
    # Celery 5.4's JSON serializer rejects Decimal arguments; pickle keeps money exact.
    task_serializer="pickle",
    result_serializer="pickle",
    accept_content=["json", "pickle"],
    timezone="UTC",
    enable_utc=True,
    task_default_queue="claims",
    worker_prefetch_multiplier=1,
    task_acks_late=False,
    result_expires=3600,
    broker_transport_options={"visibility_timeout": 3600},
)

celery_app.conf.beat_schedule = {
    "adjudicate-pending": {
        "task": "claims.adjudicate_pending",
        "schedule": 60.0,
    },
    "dispatch-pending-payments": {
        "task": "claims.dispatch_pending_payments",
        "schedule": 300.0,
    },
    "score-recent-claims": {
        "task": "claims.score_recent_claims",
        "schedule": 900.0,
        "kwargs": {"hours": 24},
    },
    "release-reserves": {
        "task": "claims.release_reserves",
        "schedule": 86400.0,
    },
    "dunning": {
        "task": "claims.run_dunning",
        "schedule": 3600.0,
    },
    "check-sla": {
        "task": "claims.check_sla",
        "schedule": 300.0,
    },
    "cede-payments": {
        "task": "claims.cede_payments",
        "schedule": 3600.0,
    },
    "deliver-webhooks": {
        "task": "claims.deliver_webhooks",
        "schedule": 30.0,
    },
    "reconcile-statement": {
        "task": "claims.reconcile_statement",
        "schedule": 6 * 3600.0,
    },
    "warehouse-export": {
        "task": "claims.warehouse_export",
        "schedule": 86400.0,
    },
    "detect-fraud-rings": {
        "task": "claims.detect_fraud_rings",
        "schedule": 3600.0,
    },
    "send-survey-invites": {
        "task": "claims.send_survey_invites",
        "schedule": 3600.0,
    },
    "run-scheduled-reports": {
        "task": "claims.run_scheduled_reports",
        "schedule": 1800.0,
    },
}
