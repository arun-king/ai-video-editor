"""Celery tasks for FFmpeg media metadata extraction."""

from __future__ import annotations

import logging
from uuid import UUID

from celery.exceptions import MaxRetriesExceededError

from app.database.session import SessionLocal
from app.models.video import Video, VideoStatus
from app.services.media_analysis_service import MediaAnalysisError, analyze_media
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="app.workers.tasks.metadata.extract_media_metadata",
    max_retries=2,
    default_retry_delay=10,
    acks_late=True,
)
def extract_media_metadata(
    self,
    file_path: str,
    video_id: str | None = None,
    generate_thumbnail: bool = True,
) -> dict:
    """
    Asynchronously analyze a media file with FFmpeg/ffprobe.

    Returns a JSON-serializable MediaMetadata dict.
    When video_id is provided, persists fields onto the Video row.
    """
    self.update_state(state="STARTED", meta={"file_path": file_path})

    if video_id:
        _set_video_status(video_id, VideoStatus.PROCESSING)

    try:
        metadata = analyze_media(file_path, generate_thumb=generate_thumbnail)
    except MediaAnalysisError as exc:
        logger.error("Metadata extraction failed for %s: %s", file_path, exc)
        try:
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            if video_id:
                _mark_video_failed(video_id, str(exc))
            raise

    if video_id:
        _persist_video_metadata(video_id, metadata)

    return metadata


def _set_video_status(video_id: str, status: VideoStatus) -> None:
    db = SessionLocal()
    try:
        video = db.get(Video, UUID(video_id))
        if video is None:
            return
        video.status = status
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to set status for video %s", video_id)
    finally:
        db.close()


def _persist_video_metadata(video_id: str, metadata: dict) -> None:
    db = SessionLocal()
    try:
        video = db.get(Video, UUID(video_id))
        if video is None:
            logger.warning("Video %s not found; skipping DB update", video_id)
            return

        video.duration = metadata.get("duration")
        video.width = metadata.get("width")
        video.height = metadata.get("height")
        video.fps = metadata.get("fps")
        video.codec = metadata.get("codec")
        video.thumbnail_url = metadata.get("thumbnail_url") or metadata.get("thumbnail_path")
        video.extra_metadata = {
            "format_name": metadata.get("format_name"),
            "size_bytes": metadata.get("size_bytes"),
            "bit_rate": metadata.get("bit_rate"),
            "audio": metadata.get("audio"),
            "video": metadata.get("video"),
            "has_audio": metadata.get("has_audio"),
            "has_video": metadata.get("has_video"),
            "extra": metadata.get("extra"),
            "thumbnail_path": metadata.get("thumbnail_path"),
        }
        video.status = VideoStatus.ANALYZED
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to persist metadata for video %s", video_id)
        raise
    finally:
        db.close()


def _mark_video_failed(video_id: str, error: str) -> None:
    db = SessionLocal()
    try:
        video = db.get(Video, UUID(video_id))
        if video is None:
            return
        video.status = VideoStatus.FAILED
        video.extra_metadata = {**(video.extra_metadata or {}), "error": error}
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to mark video %s as failed", video_id)
    finally:
        db.close()
