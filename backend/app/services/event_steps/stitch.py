"""Stitch approved event steps into one final reel with soft joins."""

from __future__ import annotations

import logging
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List
from uuid import UUID

from app.core.config import settings
from app.services.event_steps import session as step_session
from app.services.render.engine import RenderEngineError
from app.utils.paths import resolve_upload_path, upload_root

logger = logging.getLogger(__name__)


def _public_url(file_path: str) -> str:
    normalized = file_path.replace("\\", "/")
    idx = normalized.lower().find("uploads/")
    relative = normalized[idx:] if idx >= 0 else f"uploads/{normalized.lstrip('/')}"
    return "/" + relative.lstrip("/")


def _resolve_step_output(path_str: str, project_id: str, step_id: str) -> Path:
    found = resolve_upload_path(path_str)
    if found is not None:
        return found
    fallback = upload_root() / "event_steps" / str(project_id) / f"{step_id}.mp4"
    if fallback.is_file():
        return fallback.resolve()
    return Path(str(path_str or ""))


def _probe_duration(ffprobe: str, path: Path) -> float:
    r = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        return float((r.stdout or "2").strip() or 2)
    except ValueError:
        return 2.0


def _probe_ok(ffprobe: str, path: Path) -> bool:
    """True when file has a readable video stream and positive duration."""
    if not path.is_file() or path.stat().st_size < 1000:
        return False
    r = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_type:format=duration",
            "-of",
            "csv=p=0",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode != 0:
        return False
    out = (r.stdout or "").strip().lower()
    if "video" not in out:
        return False
    # Reject obviously broken decodes
    err = (r.stderr or "").lower()
    if "invalid nal" in err or "error splitting" in err:
        return False
    return True


def _normalize_segment(
    ff: str,
    src: Path,
    dst: Path,
    *,
    width: int = 1920,
    height: int = 1080,
    fps: int = 24,
) -> None:
    """Bake one step clip to a constant-format segment (video + stereo AAC)."""
    vf = (
        f"fps={fps},"
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
        "setsar=1,format=yuv420p"
    )
    cmd = [
        ff,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-vf",
        vf,
        "-af",
        "aformat=sample_rates=48000:channel_layouts=stereo",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "-pix_fmt",
        "yuv420p",
        str(dst),
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)


def _concat_filter(ff: str, segments: List[Path], output_path: Path) -> None:
    """Lossless-timeline concat of already-normalized segments via filter."""
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error"]
    for seg in segments:
        cmd += ["-i", str(seg)]
    n = len(segments)
    parts = "".join(f"[{i}:v][{i}:a]" for i in range(n))
    filt = f"{parts}concat=n={n}:v=1:a=1[v][a]"
    cmd += [
        "-filter_complex",
        filt,
        "-map",
        "[v]",
        "-map",
        "[a]",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "-pix_fmt",
        "yuv420p",
        str(output_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)


def _xfade_chain(
    ff: str,
    segments: List[Path],
    durations: List[float],
    output_path: Path,
    *,
    crossfade: float,
) -> None:
    filters: List[str] = []
    for i in range(len(segments)):
        filters.append(
            f"[{i}:v]setpts=PTS-STARTPTS,format=yuv420p[v{i}];"
            f"[{i}:a]asetpts=PTS-STARTPTS[a{i}]"
        )
    cf = max(0.25, min(0.9, float(crossfade)))
    cur_v, cur_a = "v0", "a0"
    total = durations[0]
    for i in range(1, len(segments)):
        this_cf = min(cf, durations[i - 1] * 0.25, durations[i] * 0.25)
        this_cf = max(0.2, this_cf)
        offset = max(0.0, total - this_cf)
        out_v, out_a = f"vx{i}", f"ax{i}"
        filters.append(
            f"[{cur_v}][v{i}]xfade=transition=fade:duration={this_cf:.4f}:offset={offset:.4f}[{out_v}]"
        )
        filters.append(
            f"[{cur_a}][a{i}]acrossfade=d={this_cf:.4f}:c1=tri:c2=tri[{out_a}]"
        )
        cur_v, cur_a = out_v, out_a
        total = total + durations[i] - this_cf

    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error"]
    for seg in segments:
        cmd += ["-i", str(seg)]
    cmd += [
        "-filter_complex",
        ";".join(filters),
        "-map",
        f"[{cur_v}]",
        "-map",
        f"[{cur_a}]",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "-pix_fmt",
        "yuv420p",
        str(output_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)


def stitch_approved_steps(project_id: str | UUID, *, crossfade: float = 0.65) -> Dict[str, Any]:
    """
    Join all approved step MP4s into one playable reel.

    Always normalizes segments first so codecs/fps match, then blends with
    xfade (fallback: filter concat). Validates the output before returning.
    """
    session = step_session.load_session(project_id)
    if not session:
        raise ValueError("No event session")
    if not step_session.all_steps_approved(session):
        raise PermissionError("Approve every step before building the final reel")

    paths: List[Path] = []
    for step in session["steps"]:
        p = _resolve_step_output(
            str(step.get("output_path") or ""),
            str(project_id),
            str(step["id"]),
        )
        if not p.is_file():
            raise FileNotFoundError(
                f"Missing output for step '{step.get('title') or step['id']}'. "
                "Regenerate that step preview, then try Build final reel again."
            )
        paths.append(p)

    session["final_status"] = "generating"
    step_session.save_session(session)

    out_dir = upload_root() / "event_steps" / str(project_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    output_path = out_dir / "final_reel.mp4"
    partial = out_dir / "final_reel.partial.mp4"
    ff = settings.ffmpeg_path
    ffprobe = settings.ffprobe_path or ff.replace("ffmpeg", "ffprobe")

    tmp_dir = Path(tempfile.mkdtemp(prefix="event_stitch_"))
    try:
        segments: List[Path] = []
        durations: List[float] = []
        for i, src in enumerate(paths):
            seg = tmp_dir / f"seg_{i:02d}.mp4"
            _normalize_segment(ff, src, seg)
            if not _probe_ok(ffprobe, seg):
                raise RenderEngineError(f"Failed to normalize step segment {i}")
            segments.append(seg)
            durations.append(_probe_duration(ffprobe, seg))

        if partial.exists():
            partial.unlink()

        if len(segments) == 1:
            shutil.copy2(segments[0], partial)
        else:
            try:
                _xfade_chain(ff, segments, durations, partial, crossfade=crossfade)
                if not _probe_ok(ffprobe, partial):
                    raise RenderEngineError("xfade output failed probe")
            except Exception as exc:
                logger.warning("xfade stitch failed (%s) — using concat filter", exc)
                if partial.exists():
                    partial.unlink()
                _concat_filter(ff, segments, partial)

        if not _probe_ok(ffprobe, partial):
            session = step_session.load_session(project_id)
            if session:
                session["final_status"] = "failed"
                step_session.save_session(session)
            raise RenderEngineError(
                "Final reel is unreadable after stitch. Try regenerating step previews."
            )

        # Atomic replace so browsers never see a half-written file
        if output_path.exists():
            output_path.unlink()
        partial.replace(output_path)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    url = _public_url(str(output_path))
    session = step_session.load_session(project_id)
    session["final_status"] = "ready"
    session["final_output_path"] = str(output_path)
    session["final_output_url"] = url
    session["updated_at"] = step_session._now()
    step_session.save_session(session)
    return {
        "project_id": str(project_id),
        "status": "ready",
        "output_path": str(output_path),
        "output_url": url,
        "file_size": output_path.stat().st_size,
        "session": session,
    }
