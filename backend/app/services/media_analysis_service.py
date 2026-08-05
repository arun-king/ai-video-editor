"""
Media analysis service — extracts video/audio metadata and thumbnails via FFmpeg.

Uses:
  - ffprobe  → duration, resolution, FPS, codec, audio streams
  - ffmpeg   → thumbnail frame extraction
"""

from __future__ import annotations

import json
import logging
import subprocess
from fractions import Fraction
from pathlib import Path
from typing import Any, Optional

from fastapi import HTTPException

from app.core.config import settings

logger = logging.getLogger(__name__)


class MediaAnalysisError(Exception):
    """Raised when FFmpeg/ffprobe fails to analyze a file."""


# ── Low-level helpers ─────────────────────────────────────────

def _run(cmd: list[str], *, timeout: int = 120) -> subprocess.CompletedProcess:
    """Run a subprocess and raise MediaAnalysisError on failure."""
    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise MediaAnalysisError(
            f"Executable not found: {cmd[0]}. Is FFmpeg installed?"
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise MediaAnalysisError(f"Command timed out after {timeout}s: {cmd[0]}") from exc


def _parse_fps(rate: Optional[str]) -> Optional[float]:
    """Parse ffprobe frame rates like '30/1' or '30000/1001' into float."""
    if not rate or rate in ("0/0", "N/A"):
        return None
    try:
        return round(float(Fraction(rate)), 3)
    except (ValueError, ZeroDivisionError):
        try:
            return float(rate)
        except ValueError:
            return None


def _safe_int(value: Any) -> Optional[int]:
    if value is None or value == "N/A":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _safe_float(value: Any) -> Optional[float]:
    if value is None or value == "N/A":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def resolve_media_path(file_path: str) -> Path:
    """
    Resolve a media path safely within the upload directory when relative.
    Absolute paths are allowed only if they exist.
    """
    path = Path(file_path)
    if not path.is_absolute():
        path = Path(settings.upload_dir) / path

    path = path.resolve()
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail=f"Media file not found: {file_path}")

    return path


# ── ffprobe ───────────────────────────────────────────────────

def probe(file_path: Path) -> dict:
    """
    Run ffprobe and return the raw JSON probe result.
    """
    cmd = [
        settings.ffprobe_path,
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(file_path),
    ]
    result = _run(cmd, timeout=60)
    if result.returncode != 0:
        stderr = (result.stderr or "").strip()
        raise MediaAnalysisError(f"ffprobe failed: {stderr or 'unknown error'}")

    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise MediaAnalysisError("ffprobe returned invalid JSON") from exc


# ── Thumbnail ─────────────────────────────────────────────────

def generate_thumbnail(
    file_path: Path,
    *,
    output_path: Optional[Path] = None,
    time_sec: Optional[float] = None,
) -> Path:
    """
    Extract a single JPEG frame as a thumbnail.
    Defaults to settings.thumbnail_time_sec (clamped to duration later by caller).
    """
    if output_path is None:
        thumb_dir = Path(settings.upload_dir) / "thumbnails"
        thumb_dir.mkdir(parents=True, exist_ok=True)
        output_path = thumb_dir / f"{file_path.stem}_thumb.jpg"
    else:
        output_path.parent.mkdir(parents=True, exist_ok=True)

    seek = time_sec if time_sec is not None else settings.thumbnail_time_sec
    if seek < 0:
        seek = 0.0

    cmd = [
        settings.ffmpeg_path,
        "-y",
        "-ss", str(seek),
        "-i", str(file_path),
        "-frames:v", "1",
        "-q:v", "2",
        "-vf", "scale=640:-1",
        str(output_path),
    ]
    result = _run(cmd, timeout=60)
    if result.returncode != 0 or not output_path.exists():
        # Retry from the start if mid-file seek fails (very short clips)
        if seek > 0:
            return generate_thumbnail(file_path, output_path=output_path, time_sec=0.0)
        stderr = (result.stderr or "").strip()
        raise MediaAnalysisError(f"ffmpeg thumbnail failed: {stderr or 'unknown error'}")

    return output_path


# ── Stream parsers ────────────────────────────────────────────

def _parse_video_stream(stream: dict) -> dict:
    fps = _parse_fps(stream.get("avg_frame_rate")) or _parse_fps(stream.get("r_frame_rate"))
    return {
        "index": stream.get("index", 0),
        "codec": stream.get("codec_name"),
        "width": _safe_int(stream.get("width")),
        "height": _safe_int(stream.get("height")),
        "fps": fps,
        "bit_rate": _safe_int(stream.get("bit_rate")),
        "pix_fmt": stream.get("pix_fmt"),
        "duration": _safe_float(stream.get("duration")),
    }


def _parse_audio_stream(stream: dict) -> dict:
    tags = stream.get("tags") or {}
    return {
        "index": stream.get("index", 0),
        "codec": stream.get("codec_name"),
        "sample_rate": _safe_int(stream.get("sample_rate")),
        "channels": _safe_int(stream.get("channels")),
        "channel_layout": stream.get("channel_layout"),
        "bit_rate": _safe_int(stream.get("bit_rate")),
        "duration": _safe_float(stream.get("duration")),
        "language": tags.get("language"),
    }


# ── Public API ────────────────────────────────────────────────

def analyze_media(
    file_path: str | Path,
    *,
    generate_thumb: bool = True,
    thumbnail_path: Optional[str | Path] = None,
) -> dict:
    """
    Analyze a media file and return a JSON-serializable metadata dict.

    Fields:
      duration, width, height, fps, codec, thumbnail_path/url,
      video stream, audio streams, format info
    """
    path = Path(file_path)
    if not path.is_file():
        raise MediaAnalysisError(f"File not found: {path}")

    raw = probe(path)
    streams = raw.get("streams") or []
    fmt = raw.get("format") or {}

    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]

    video_info = _parse_video_stream(video_streams[0]) if video_streams else None
    audio_info = [_parse_audio_stream(s) for s in audio_streams]

    duration = (
        _safe_float(fmt.get("duration"))
        or (video_info or {}).get("duration")
        or (audio_info[0].get("duration") if audio_info else None)
    )

    thumb_path: Optional[Path] = None
    thumb_url: Optional[str] = None
    if generate_thumb and video_info:
        # Prefer ~1s, but stay within the clip
        seek = settings.thumbnail_time_sec
        if duration is not None and duration > 0:
            seek = min(seek, max(duration * 0.1, 0.0))
        out = Path(thumbnail_path) if thumbnail_path else None
        thumb_path = generate_thumbnail(path, output_path=out, time_sec=seek)
        # Relative URL under /uploads for static serving if mounted later
        try:
            rel = thumb_path.relative_to(Path(settings.upload_dir).resolve())
            thumb_url = f"/uploads/{rel.as_posix()}"
        except ValueError:
            thumb_url = str(thumb_path)

    metadata = {
        "file_path": str(path),
        "duration": duration,
        "width": (video_info or {}).get("width"),
        "height": (video_info or {}).get("height"),
        "fps": (video_info or {}).get("fps"),
        "codec": (video_info or {}).get("codec"),
        "format_name": fmt.get("format_name"),
        "size_bytes": _safe_int(fmt.get("size")) or path.stat().st_size,
        "bit_rate": _safe_int(fmt.get("bit_rate")),
        "thumbnail_path": str(thumb_path) if thumb_path else None,
        "thumbnail_url": thumb_url,
        "video": video_info,
        "audio": audio_info,
        "has_audio": bool(audio_info),
        "has_video": bool(video_info),
        "extra": {
            "nb_streams": _safe_int(fmt.get("nb_streams")),
            "format_long_name": fmt.get("format_long_name"),
            "tags": fmt.get("tags") or {},
        },
    }
    return metadata


def analyze_media_safe(file_path: str | Path, *, generate_thumb: bool = True) -> dict:
    """
    Same as analyze_media but converts MediaAnalysisError into HTTPException
    for use inside FastAPI request handlers.
    """
    try:
        return analyze_media(file_path, generate_thumb=generate_thumb)
    except MediaAnalysisError as exc:
        logger.exception("Media analysis failed for %s", file_path)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
