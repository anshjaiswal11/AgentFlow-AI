"""Celery application configuration."""
from __future__ import annotations

from celery import Celery

from app.config import settings

celery_app = Celery(
    "agentflow",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.execution.tasks",
    ],
)

celery_app.conf.update(
    task_serializer=settings.CELERY_TASK_SERIALIZER,
    result_serializer=settings.CELERY_RESULT_SERIALIZER,
    accept_content=settings.CELERY_ACCEPT_CONTENT,
    timezone=settings.CELERY_TIMEZONE,
    enable_utc=True,
    broker_connection_retry_on_startup=False,
    broker_connection_max_retries=1,
    # Task behavior
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    # Result expiration
    result_expires=86400,  # 24 hours
    # Beat schedule (periodic tasks)
    beat_schedule={
        "cleanup-stale-executions": {
            "task": "app.execution.tasks.cleanup_stale_executions",
            "schedule": 3600.0,  # every hour
        },
    },
)

if __name__ == "__main__":
    celery_app.start()
