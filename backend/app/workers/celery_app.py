"""Celery application — configured with Redis broker and result backend."""

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "wedding_editor",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        "app.workers.tasks.metadata",
        "app.workers.tasks.beat_detection",
        "app.workers.tasks.scene_detection",
        "app.workers.tasks.highlight_detection",
        "app.workers.tasks.render",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    result_expires=3600,  # Results expire after 1 hour
)


@celery_app.task(bind=True, name="app.workers.celery_app.health_check")
def health_check(self):
    """Simple health check task to verify Celery is running."""
    return {"status": "ok", "worker": self.request.hostname}
