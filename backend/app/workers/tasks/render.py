"""Celery task for FFmpeg timeline rendering."""

from __future__ import annotations

import logging

from app.services.render.engine import RenderEngineError
from app.services.render_service import execute_render_job
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="app.workers.tasks.render.render_project_async",
    max_retries=0,
    acks_late=True,
    soft_time_limit=60 * 60 * 5,
    time_limit=60 * 60 * 6,
)
def render_project_async(self, job_id: str) -> dict:
    """Render the active project timeline to 1080p or 4K via FFmpeg."""
    self.update_state(state="STARTED", meta={"job_id": job_id, "progress": 0})

    def on_progress(fraction: float) -> None:
        self.update_state(
            state="STARTED",
            meta={"job_id": job_id, "progress": round(fraction * 100, 2)},
        )

    try:
        return execute_render_job(job_id, on_progress=on_progress)
    except RenderEngineError as exc:
        logger.error("Render failed for job %s: %s", job_id, exc)
        raise
