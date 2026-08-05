"""
Beat detection endpoints — Librosa BPM and beat timestamp extraction.

POST /beats/detect           → analyze audio, return structured JSON
GET  /beats/music/{music_id} → persisted beat data for a Music record
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DBSession
from app.models.music import Music, MusicStatus
from app.models.project import Project
from app.schemas.beat import BeatDetectionRequest, BeatDetectionResult
from app.services.beat_detection_service import (
    detect_beats_with_structure_safe,
    resolve_audio_path,
)

router = APIRouter(prefix="/beats", tags=["Beats"])


@router.post(
    "/detect",
    response_model=BeatDetectionResult,
    status_code=status.HTTP_200_OK,
    summary="Detect BPM, tempo, and beat timestamps in an audio file",
    responses={
        404: {"description": "Audio file not found"},
        422: {"description": "Invalid or unsupported audio file"},
    },
)
def detect_beats_endpoint(
    body: BeatDetectionRequest,
    db: DBSession,
    current_user: CurrentUser,
):
    """
    Analyze an uploaded audio file with Librosa.

    Returns BPM, tempo, beat timestamps, and music-structure section timestamps
    (intro / verse / pre-chorus / chorus / bridge / drop / outro).
    """
    path = resolve_audio_path(body.file_path)

    if body.music_id is not None:
        music = db.get(Music, body.music_id)
        if music is None:
            raise HTTPException(status_code=404, detail="Music track not found")
        _assert_music_owner(db, music, current_user.id)
        music.status = MusicStatus.ANALYZING
        db.commit()

    try:
        result = detect_beats_with_structure_safe(path)
    except HTTPException:
        if body.music_id is not None:
            music = db.get(Music, body.music_id)
            if music is not None:
                music.status = MusicStatus.FAILED
                db.commit()
        raise

    if body.music_id is not None:
        _persist_music_beats(db, body.music_id, result)

    return BeatDetectionResult(**{k: result[k] for k in (
        "file_path", "duration", "bpm", "tempo", "beat_timestamps",
        "beat_strengths", "beat_count", "sample_rate",
    )}, sections=result.get("sections") or [])


@router.get(
    "/music/{music_id}",
    response_model=BeatDetectionResult,
    summary="Get persisted beat detection results for a music track",
)
def get_music_beats(
    music_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Return stored beat metadata after analysis completes."""
    music = db.get(Music, music_id)
    if music is None:
        raise HTTPException(status_code=404, detail="Music track not found")
    _assert_music_owner(db, music, current_user.id)

    if music.status == MusicStatus.FAILED:
        raise HTTPException(status_code=422, detail="Beat detection failed for this track")

    if music.bpm is None and music.status != MusicStatus.ANALYZED:
        raise HTTPException(status_code=404, detail="Beat analysis not yet available")

    beats_data = music.beats or {}
    beat_timestamps = beats_data.get("beat_timestamps") or beats_data.get("timestamps") or []
    beat_strengths = beats_data.get("beat_strengths") or []

    return BeatDetectionResult(
        file_path=music.file_path,
        duration=music.duration or 0.0,
        bpm=music.bpm or 0.0,
        tempo=music.bpm or beats_data.get("tempo") or 0.0,
        beat_timestamps=beat_timestamps,
        beat_strengths=beat_strengths,
        beat_count=len(beat_timestamps),
        sample_rate=beats_data.get("sample_rate", 0),
        sections=beats_data.get("sections") or [],
    )


def _persist_music_beats(db: DBSession, music_id: UUID, result: dict) -> None:
    music = db.get(Music, music_id)
    if music is None:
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


def _assert_music_owner(db: DBSession, music: Music, user_id) -> None:
    project = db.get(Project, music.project_id)
    if project is None or project.owner_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized for this music track")
