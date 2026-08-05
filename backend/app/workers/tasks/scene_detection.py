"""Celery tasks for PySceneDetect scene detection."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from celery.exceptions import MaxRetriesExceededError

from app.core.config import settings
from app.database.session import SessionLocal
from app.models.ai_analysis import AIAnalysis, AnalysisStatus, AnalysisType
from app.models.video import Video, VideoStatus
from app.services.scene_detection_service import SceneDetectionError, detect_scenes
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="app.workers.tasks.scene_detection.detect_scenes_async",
    max_retries=1,
    default_retry_delay=15,
    acks_late=True,
)
def detect_scenes_async(
    self,
    video_id: str,
    analysis_id: str,
    threshold: float = 27.0,
    min_scene_len: float = 0.5,
    split_clips: bool = False,
) -> dict:
    """
    Detect scenes for a video and persist results on the AIAnalysis row.
    """
    self.update_state(state="STARTED", meta={"video_id": video_id})
    _set_analysis_running(analysis_id)

    db = SessionLocal()
    try:
        video = db.get(Video, UUID(video_id))
        if video is None:
            raise SceneDetectionError(f"Video not found: {video_id}")

        file_path = video.file_path
        video.status = VideoStatus.PROCESSING
        db.commit()
    finally:
        db.close()

    output_dir = Path(settings.upload_dir) / "scenes" / video_id

    try:
        payload = detect_scenes(
            file_path,
            threshold=threshold,
            min_scene_len=min_scene_len,
            split_clips=split_clips,
            output_dir=output_dir,
        )
    except SceneDetectionError as exc:
        logger.error("Scene detection failed for video %s: %s", video_id, exc)
        try:
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            _mark_analysis_failed(analysis_id, video_id, str(exc))
            raise

    result = {
        "video_id": video_id,
        "analysis_id": analysis_id,
        **payload,
        "status": "completed",
    }
    _persist_analysis_success(analysis_id, video_id, result)
    return result


def _set_analysis_running(analysis_id: str) -> None:
    db = SessionLocal()
    try:
        row = db.get(AIAnalysis, UUID(analysis_id))
        if row is None:
            return
        row.status = AnalysisStatus.RUNNING
        row.started_at = datetime.now(timezone.utc)
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to mark analysis %s running", analysis_id)
    finally:
        db.close()


def _persist_analysis_success(analysis_id: str, video_id: str, result: dict) -> None:
    db = SessionLocal()
    try:
        row = db.get(AIAnalysis, UUID(analysis_id))
        if row is None:
            logger.warning("AIAnalysis %s not found", analysis_id)
            return

        row.result = {
            "file_path": result.get("file_path"),
            "scene_count": result.get("scene_count"),
            "scenes": result.get("scenes"),
            "threshold": result.get("threshold"),
            "min_scene_len": result.get("min_scene_len"),
            "video_duration": result.get("video_duration"),
        }
        row.score = None
        row.status = AnalysisStatus.COMPLETED
        row.completed_at = datetime.now(timezone.utc)
        row.error_message = None

        video = db.get(Video, UUID(video_id))
        if video is not None:
            video.status = VideoStatus.ANALYZED

        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to persist scene results for analysis %s", analysis_id)
        raise
    finally:
        db.close()


def _mark_analysis_failed(analysis_id: str, video_id: str, error: str) -> None:
    db = SessionLocal()
    try:
        row = db.get(AIAnalysis, UUID(analysis_id))
        if row is not None:
            row.status = AnalysisStatus.FAILED
            row.error_message = {"error": error}
            row.completed_at = datetime.now(timezone.utc)

        video = db.get(Video, UUID(video_id))
        if video is not None:
            video.status = VideoStatus.FAILED

        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to mark analysis %s failed", analysis_id)
    finally:
        db.close()
