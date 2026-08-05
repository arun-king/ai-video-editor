"""
Beat detection service — extracts BPM, tempo, and beat timestamps via Librosa.

Handles invalid, empty, and unsupported audio files with clear errors.

Phase 6 extends this module with music-structure section timestamps via
``detect_beats_with_structure`` (reuses ``detect_beats``; does not rewrite it).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import librosa
import numpy as np
from fastapi import HTTPException

from app.core.config import settings

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".opus", ".webm"}


class BeatDetectionError(Exception):
    """Raised when beat detection cannot process an audio file."""


def resolve_audio_path(file_path: str) -> Path:
    """
    Resolve an audio path safely within the upload directory when relative.
    Works even if uvicorn/celery were started from a different working directory.
    """
    from app.utils.paths import resolve_upload_path, upload_root

    path = resolve_upload_path(file_path)
    if path is None:
        raise HTTPException(status_code=404, detail=f"Audio file not found: {file_path}")

    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Unsupported audio format: {path.suffix!r}. "
                f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
            ),
        )

    if path.stat().st_size == 0:
        raise HTTPException(status_code=422, detail="Audio file is empty")

    root = upload_root()
    try:
        path.relative_to(root)
    except ValueError:
        if "uploads" not in {p.lower() for p in path.parts}:
            raise HTTPException(status_code=400, detail="Audio path outside upload directory")

    return path


def detect_beats(file_path: str | Path) -> dict:
    """
    Analyze an audio file and return structured beat metadata.

    Returns:
        duration, bpm, tempo, beat_timestamps, beat_count, sample_rate
    """
    path = Path(file_path)
    if not path.is_file():
        raise BeatDetectionError(f"File not found: {path}")

    if path.stat().st_size == 0:
        raise BeatDetectionError("Audio file is empty")

    suffix = path.suffix.lower()
    if suffix and suffix not in SUPPORTED_EXTENSIONS:
        raise BeatDetectionError(
            f"Unsupported audio format: {suffix}. "
            f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    try:
        y, sr = librosa.load(str(path), sr=None, mono=True)
    except Exception as exc:
        logger.warning("Librosa failed to load %s: %s", path, exc)
        raise BeatDetectionError(
            "Invalid or unreadable audio file. "
            "Ensure the file is a valid audio format and not corrupted."
        ) from exc

    if y is None or len(y) == 0:
        raise BeatDetectionError("Audio file contains no decodable samples")

    if not np.isfinite(y).all():
        raise BeatDetectionError("Audio file contains invalid sample data")

    duration = float(librosa.get_duration(y=y, sr=sr))
    if duration <= 0:
        raise BeatDetectionError("Audio file has zero duration")

    try:
        tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    except Exception as exc:
        logger.warning("Beat tracking failed for %s: %s", path, exc)
        raise BeatDetectionError("Beat detection failed for this audio file") from exc

    bpm = float(np.atleast_1d(tempo)[0])
    if not np.isfinite(bpm) or bpm <= 0:
        bpm = 0.0

    beat_frames = np.atleast_1d(beat_frames).astype(int)
    beat_times = librosa.frames_to_time(beat_frames, sr=sr)
    beat_timestamps = [round(float(t), 4) for t in np.atleast_1d(beat_times)]

    # Per-beat musical energy from onset envelope (drives cuts / motion intensity)
    beat_strengths: list[float] = []
    try:
        onset_env = librosa.onset.onset_strength(y=y, sr=sr)
        if len(onset_env) > 0 and len(beat_frames) > 0:
            safe_frames = np.clip(beat_frames, 0, len(onset_env) - 1)
            raw = onset_env[safe_frames].astype(float)
            med = float(np.median(raw)) if len(raw) else 1.0
            if med <= 1e-8:
                med = float(np.mean(raw)) if len(raw) else 1.0
            if med <= 1e-8:
                med = 1.0
            # Normalize so typical beats ≈ 1.0, peaks ≈ 1.5–2.5
            normed = np.clip(raw / med, 0.35, 2.6)
            beat_strengths = [round(float(v), 4) for v in normed]
    except Exception as exc:
        logger.warning("Onset strength failed for %s: %s — defaulting to 1.0", path, exc)

    if len(beat_strengths) != len(beat_timestamps):
        beat_strengths = [1.0] * len(beat_timestamps)

    return {
        "file_path": str(path),
        "duration": round(duration, 3),
        "bpm": round(bpm, 2),
        "tempo": round(bpm, 2),
        "beat_timestamps": beat_timestamps,
        "beat_strengths": beat_strengths,
        "beat_count": len(beat_timestamps),
        "sample_rate": int(sr),
    }


def detect_beats_with_structure(file_path: str | Path) -> dict:
    """
    Extend Beat Detection with music-structure section timestamps.

    Reuses ``detect_beats`` unchanged, then attaches:
      sections: [{label, start, end}, ...]
    Labels: intro | verse | pre-chorus | chorus | bridge | drop | outro
    """
    from app.services.music_structure_service import (
        detect_beats_with_structure as _with_structure,
    )

    return _with_structure(file_path)


def detect_beats_safe(file_path: str | Path) -> dict:
    """Same as detect_beats but maps errors to HTTPException for FastAPI handlers."""
    try:
        return detect_beats(file_path)
    except BeatDetectionError as exc:
        logger.exception("Beat detection failed for %s", file_path)
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def detect_beats_with_structure_safe(file_path: str | Path) -> dict:
    """Safe wrapper for beat detection + music structure extension."""
    try:
        return detect_beats_with_structure(file_path)
    except BeatDetectionError as exc:
        logger.exception("Beat/structure detection failed for %s", file_path)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
