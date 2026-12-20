import os

from celery import Celery


broker_url = os.environ.get("CELERY_BROKER_URL")
result_backend = os.environ.get("CELERY_RESULT_BACKEND")

if not broker_url or not result_backend:
    raise RuntimeError(
        "CELERY_BROKER_URL and CELERY_RESULT_BACKEND must be configured."
    )

celery_app = Celery(
    "routex",
    broker=broker_url,
    backend=result_backend,
    include=["app.tasks"],
)

celery_app.conf.update(
    accept_content=["json"],
    enable_utc=True,
    result_serializer="json",
    task_serializer="json",
    task_track_started=True,
    timezone="UTC",
)
