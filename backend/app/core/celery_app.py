from celery import Celery


from app.core.config import settings


broker_url, result_backend = settings.require_celery_urls()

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
