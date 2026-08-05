"""Celery tasks for AI highlight detection (OpenCV + MediaPipe)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from uuid import UUID

from celery.exceptions import MaxRetriesExceededError
from sqlalchemy import select

from app.database.session import SessionLocal
from app.models.ai_analysis import AIAnalysis, AnalysisStatus, AnalysisType
from app.models.video import Video, VideoStatus
from app.services.highlight_detection_service import (
    HighlightDetectionError,
    detect_highlights,
)
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="app.workers.tasks.highlight_detection.detect_highlights_async",
    max_retries=1,
    default_retry_delay=20,
    acks_late=True,
)
def detect_highlights_async(
    self,
    video_id: str,
    analysis_id: str,
    top_n: int = 10,
    sample_fps: float = 2.0,
    threshold: float = 27.0,
    min_scene_len: float = 0.5,
    min_score: float = 0.0,
) -> dict:
    """Score scenes and persist ranked highlights on AIAnalysis (CLIP_SCORING)."""
    self.update_state(state="STARTED", meta={"video_id": video_id})
    _set_analysis_running(analysis_id)

    db = SessionLocal()
    try:
        video = db.get(Video, UUID(video_id))
        if video is None:
            raise HighlightDetectionError(f"Video not found: {video_id}")
        file_path = video.file_path
        video.status = VideoStatus.PROCESSING
        db.commit()

        # Reuse latest scene list if available
        scenes = None
        scene_row = db.scalars(
            select(AIAnalysis)
            .where(
                AIAnalysis.video_id == UUID(video_id),
                AIAnalysis.analysis_type == AnalysisType.SCENE_DETECTION,
                AIAnalysis.status == AnalysisStatus.COMPLETED,
            )
            .order_by(AIAnalysis.created_at.desc())
            .limit(1)
        ).first()
        if scene_row and scene_row.result:
            scenes = scene_row.result.get("scenes")
    finally:
        db.close()

    try:
        payload = detect_highlights(
            file_path,
            scenes=scenes,
            top_n=top_n,
            sample_fps=sample_fps,
            threshold=threshold,
            min_scene_len=min_scene_len,
            min_score=min_score,
        )
    except HighlightDetectionError as exc:
        logger.error("Highlight detection failed for video %s: %s", video_id, exc)
        try:
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            _mark_failed(analysis_id, video_id, str(exc))
            raise

    result = {
        "video_id": video_id,
        "analysis_id": analysis_id,
        **payload,
        "status": "completed",
    }
    _persist_success(analysis_id, video_id, result)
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


def _persist_success(analysis_id: str, video_id: str, result: dict) -> None:
    db = SessionLocal()
    try:
        row = db.get(AIAnalysis, UUID(analysis_id))
        if row is None:
            return
        row.result = {
            "file_path": result.get("file_path"),
            "scene_count": result.get("scene_count"),
            "highlight_count": result.get("highlight_count"),
            "highlights": result.get("highlights"),
            "overall_score": result.get("overall_score"),
            "all_scenes_scored": result.get("all_scenes_scored"),
        }
        row.score = result.get("overall_score")
        row.status = AnalysisStatus.COMPLETED
        row.completed_at = datetime.now(timezone.utc)
        row.error_message = None

        video = db.get(Video, UUID(video_id))
        if video is not None:
            video.status = VideoStatus.ANALYZED

        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to persist highlights for analysis %s", analysis_id)
        raise
    finally:
        db.close()


def _mark_failed(analysis_id: str, video_id: str, error: str) -> None:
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
