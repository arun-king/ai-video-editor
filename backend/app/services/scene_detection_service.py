"""
Scene detection service — splits videos into scenes via PySceneDetect.

Extracts start time, end time, and duration per scene.
Optionally exports individual scene clips with FFmpeg.
"""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path
from typing import Optional

from fastapi import HTTPException

from app.core.config import settings

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {
    ".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".wmv", ".flv",
}


class SceneDetectionError(Exception):
    """Raised when scene detection cannot process a video."""


def resolve_video_path(file_path: str) -> Path:
    """Resolve a video path within the upload directory when relative."""
    path = Path(file_path)
    if not path.is_absolute():
        path = Path(settings.upload_dir) / path

    path = path.resolve()
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail=f"Video file not found: {file_path}")

    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Unsupported video format: {path.suffix!r}. "
                f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
            ),
        )

    if path.stat().st_size == 0:
        raise HTTPException(status_code=422, detail="Video file is empty")

    return path


def detect_scenes(
    file_path: str | Path,
    *,
    threshold: float = 27.0,
    min_scene_len: float = 0.5,
    split_clips: bool = False,
    output_dir: Optional[str | Path] = None,
) -> dict:
    """
    Detect scene boundaries in a video.

    Returns JSON-serializable dict with scene start/end/duration (and optional clip paths).
    """
    path = Path(file_path)
    if not path.is_file():
        raise SceneDetectionError(f"File not found: {path}")
    if path.stat().st_size == 0:
        raise SceneDetectionError("Video file is empty")

    try:
        from scenedetect import ContentDetector, SceneManager, open_video
    except ImportError as exc:
        raise SceneDetectionError(
            "PySceneDetect is not installed. Run: pip install 'scenedetect[opencv]'"
        ) from exc

    try:
        video = open_video(str(path))
    except Exception as exc:
        logger.warning("Failed to open video %s: %s", path, exc)
        raise SceneDetectionError(
            "Invalid or unreadable video file for scene detection."
        ) from exc

    fps = float(video.frame_rate) if video.frame_rate else 0.0
    min_scene_frames = max(1, int(round(min_scene_len * fps))) if fps > 0 else 15

    manager = SceneManager()
    manager.add_detector(ContentDetector(threshold=threshold, min_scene_len=min_scene_frames))

    try:
        manager.detect_scenes(video)
        scene_list = manager.get_scene_list()
    except Exception as exc:
        logger.warning("Scene detection failed for %s: %s", path, exc)
        raise SceneDetectionError("Scene detection failed for this video.") from exc

    # If no cuts found, treat the whole video as one scene
    if not scene_list:
        duration_sec = float(video.duration.get_seconds()) if video.duration else 0.0
        scene_list = [(video.base_timecode, video.base_timecode + video.duration)]

    scenes: list[dict] = []
    for i, (start, end) in enumerate(scene_list):
        start_sec = round(float(start.get_seconds()), 3)
        end_sec = round(float(end.get_seconds()), 3)
        scenes.append({
            "index": i,
            "start_time": start_sec,
            "end_time": end_sec,
            "duration": round(max(0.0, end_sec - start_sec), 3),
            "start_frame": int(start.get_frames()),
            "end_frame": int(end.get_frames()),
            "clip_path": None,
        })

    video_duration = scenes[-1]["end_time"] if scenes else None

    if split_clips and scenes:
        clip_dir = Path(output_dir) if output_dir else (
            Path(settings.upload_dir) / "scenes" / path.stem
        )
        clip_dir.mkdir(parents=True, exist_ok=True)
        _split_scenes_ffmpeg(path, scenes, clip_dir)

    return {
        "file_path": str(path),
        "scene_count": len(scenes),
        "scenes": scenes,
        "threshold": threshold,
        "min_scene_len": min_scene_len,
        "video_duration": video_duration,
    }


def _split_scenes_ffmpeg(source: Path, scenes: list[dict], output_dir: Path) -> None:
    """Export each scene as a separate MP4 using FFmpeg stream copy when possible."""
    for scene in scenes:
        out_name = f"scene_{scene['index']:04d}.mp4"
        out_path = output_dir / out_name
        start = scene["start_time"]
        duration = scene["duration"]
        if duration <= 0:
            continue

        cmd = [
            settings.ffmpeg_path,
            "-y",
            "-ss", str(start),
            "-i", str(source),
            "-t", str(duration),
            "-c", "copy",
            "-avoid_negative_ts", "make_zero",
            str(out_path),
        ]
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=300, check=False
            )
            if result.returncode != 0 or not out_path.exists():
                # Fallback: re-encode if stream copy fails
                cmd_re = [
                    settings.ffmpeg_path,
                    "-y",
                    "-ss", str(start),
                    "-i", str(source),
                    "-t", str(duration),
                    "-c:v", "libx264",
                    "-c:a", "aac",
                    "-movflags", "+faststart",
                    str(out_path),
                ]
                result = subprocess.run(
                    cmd_re, capture_output=True, text=True, timeout=600, check=False
                )
            if out_path.exists():
                scene["clip_path"] = str(out_path)
            else:
                logger.warning(
                    "Failed to export scene %s: %s",
                    scene["index"],
                    (result.stderr or "")[-500:],
                )
        except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
            logger.warning("FFmpeg scene split error for scene %s: %s", scene["index"], exc)


def detect_scenes_safe(
    file_path: str | Path,
    *,
    threshold: float = 27.0,
    min_scene_len: float = 0.5,
    split_clips: bool = False,
    output_dir: Optional[str | Path] = None,
) -> dict:
    """Map SceneDetectionError to HTTP 422 for FastAPI handlers."""
    try:
        return detect_scenes(
            file_path,
            threshold=threshold,
            min_scene_len=min_scene_len,
            split_clips=split_clips,
            output_dir=output_dir,
        )
    except SceneDetectionError as exc:
        logger.exception("Scene detection failed for %s", file_path)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
