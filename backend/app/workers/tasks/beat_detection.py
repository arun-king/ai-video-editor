"""Celery tasks for Librosa beat detection."""

from __future__ import annotations

import logging
from uuid import UUID

from celery.exceptions import MaxRetriesExceededError

from app.database.session import SessionLocal
from app.models.music import Music, MusicStatus
from app.services.beat_detection_service import BeatDetectionError, detect_beats_with_structure
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="app.workers.tasks.beat_detection.detect_beats_async",
    max_retries=2,
    default_retry_delay=10,
    acks_late=True,
)
def detect_beats_async(
    self,
    file_path: str,
    music_id: str | None = None,
) -> dict:
    """
    Asynchronously detect beats + music structure in an audio file.

    Returns structured JSON (beats + section timestamps) and optionally
    persists to the Music row.
    """
    self.update_state(state="STARTED", meta={"file_path": file_path})

    if music_id:
        _set_music_status(music_id, MusicStatus.ANALYZING)

    try:
        result = detect_beats_with_structure(file_path)
    except BeatDetectionError as exc:
        logger.error("Beat detection failed for %s: %s", file_path, exc)
        try:
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            if music_id:
                _mark_music_failed(music_id, str(exc))
            raise

    if music_id:
        _persist_music_beats(music_id, result)

    return result


def _set_music_status(music_id: str, status: MusicStatus) -> None:
    db = SessionLocal()
    try:
        music = db.get(Music, UUID(music_id))
        if music is None:
            return
        music.status = status
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to set status for music %s", music_id)
    finally:
        db.close()


def _persist_music_beats(music_id: str, result: dict) -> None:
    db = SessionLocal()
    try:
        music = db.get(Music, UUID(music_id))
        if music is None:
            logger.warning("Music %s not found; skipping DB update", music_id)
            return

        music.duration = result["duration"]
        music.bpm = result["bpm"]
        music.beats = {
            "tempo": result["tempo"],
            "beat_timestamps": result["beat_timestamps"],
            "beat_strengths": result.get("beat_strengths") or [],
            "beat_count": result["beat_count"],
            "sample_rate": result["sample_rate"],
            "sections": result.get("sections") or [],
        }
        music.status = MusicStatus.ANALYZED
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to persist beats for music %s", music_id)
        raise
    finally:
        db.close()


def _mark_music_failed(music_id: str, error: str) -> None:
    db = SessionLocal()
    try:
        music = db.get(Music, UUID(music_id))
        if music is None:
            return
        music.status = MusicStatus.FAILED
        music.beats = {**(music.beats or {}), "error": error}
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to mark music %s as failed", music_id)
    finally:
        db.close()
