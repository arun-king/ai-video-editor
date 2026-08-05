"""
FFmpeg rendering engine.

Features:
  - Trim clips (source in/out)
  - Merge clips (concat / xfade crossfade)
  - Background music mix
  - Crossfade transitions
  - Fade in / fade out
  - GPU acceleration when available
  - 1080p and 4K output
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from app.core.config import settings
from app.services.render.gpu import (
    VideoEncoder,
    detect_best_encoder,
    encoder_args,
    target_bitrate,
)

logger = logging.getLogger(__name__)

RESOLUTIONS = {
    "1080p": (1920, 1080),
    "1920x1080": (1920, 1080),
    "4k": (3840, 2160),
    "2160p": (3840, 2160),
    "3840x2160": (3840, 2160),
    "uhd": (3840, 2160),
}


class RenderEngineError(Exception):
    """Raised when FFmpeg rendering fails."""


@dataclass
class RenderClip:
    """One timeline clip to trim from a source video."""

    path: str
    source_start: float
    source_end: float
    transition: str = "cut"  # cut | dissolve | fadeblack | …
    transition_duration: float = 0.0
    motion_effect: str = "hold"
    motion_intensity: float = 1.0
    visual_effects: List[str] = field(default_factory=list)
    # 1.0 = realtime; keep near 1.0 for music sync. Slot length stays fixed.
    playback_speed: float = 1.0
    # Output length on the beat grid (preferred over source_end-source_start)
    timeline_duration: Optional[float] = None

    @property
    def duration(self) -> float:
        if self.timeline_duration is not None and self.timeline_duration > 0:
            return float(self.timeline_duration)
        return max(0.0, self.source_end - self.source_start)


@dataclass
class RenderOptions:
    resolution: str = "1080p"  # 1080p | 4k
    fps: int = 30
    crossfade_duration: float = 0.5
    fade_in: float = 1.0
    fade_out: float = 1.5
    music_path: Optional[str] = None
    music_volume: float = 0.85
    # Song time (seconds) where packed video t=0 aligns — usually first clip start
    music_start: float = 0.0
    prefer_gpu: bool = True
    video_bitrate: Optional[str] = None
    audio_bitrate: str = "192k"
    output_format: str = "mp4"
    # Style look
    transition_type: str = "crossfade"
    motion_effect: str = "none"
    color_grade: Optional[Dict[str, Any]] = None
    aspect_ratio: str = "16:9"
    width: Optional[int] = None
    height: Optional[int] = None


@dataclass
class RenderResult:
    output_path: str
    resolution: str
    width: int
    height: int
    fps: int
    encoder: str
    gpu_accelerated: bool
    duration: float
    file_size: int
    command: List[str] = field(default_factory=list)


def parse_resolution(value: str) -> tuple[int, int]:
    key = value.lower().replace(" ", "")
    if key in RESOLUTIONS:
        return RESOLUTIONS[key]
    m = re.match(r"^(\d+)x(\d+)$", key)
    if m:
        return int(m.group(1)), int(m.group(2))
    raise RenderEngineError(f"Unsupported resolution: {value}. Use 1080p or 4K.")


def _scale_pad_filter(width: int, height: int, fps: int, label_in: str, label_out: str) -> str:
    """Scale to cover target, center-crop/pad, set fps + pixel format."""
    return (
        f"[{label_in}]"
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
        f"setsar=1,fps={fps},format=yuv420p"
        f"[{label_out}]"
    )


def _probe_media_duration(path: Path | str) -> float:
    """Return media duration in seconds (0 if unknown)."""
    try:
        proc = subprocess.run(
            [
                settings.ffprobe_path,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=nw=1:nk=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        return max(0.0, float((proc.stdout or "").strip() or 0.0))
    except (ValueError, OSError):
        return 0.0


def _render_prepared_segment(
    clip: RenderClip,
    out_path: Path,
    *,
    width: int,
    height: int,
    fps: int,
    default_motion: str = "hold",
    edge_fade_in: float = 0.0,
    edge_fade_out: float = 0.0,
) -> float:
    """
    Bake one timeline clip to a short constant-fps MP4 (trim + speed + motion + FX).

    Motion/scale=eval=frame must NOT share a filter_complex with xfade — that
    combination drops most frames (output freezes after ~2s). Segments are
    joined in a second pass with concat (xfade offset drift also freezes).

    Slow-mo must use filter ``trim`` + ``setpts`` — never input ``-t``, which
    stops the encode by wall-clock and leaves short segments (A/V freeze at end).

    Creative motion/FX/speed must already be on ``clip`` (from TimelinePlan).
    """
    from app.services.styles.filters import motion_effect_filter, visual_effects_filter

    out_dur = max(0.05, float(clip.duration))
    speed = float(getattr(clip, "playback_speed", 1.0) or 1.0)
    speed = max(0.55, min(1.25, speed))

    source_start = max(0.0, float(clip.source_start))
    declared_avail = max(0.05, float(clip.source_end) - source_start)
    file_dur = _probe_media_duration(clip.path)
    if file_dur > 0:
        declared_avail = max(0.05, min(declared_avail, max(0.05, file_dur - source_start)))

    # Output length at this speed needs this much source (slow-mo uses less source).
    src_needed = out_dur * speed
    if declared_avail + 0.02 < src_needed:
        # Not enough source for requested slow-mo — keep full out_dur at a faster rate.
        speed = min(1.0, max(0.55, declared_avail / out_dur))
        src_needed = min(declared_avail, out_dur * speed)

    src_needed = min(declared_avail, max(0.05, src_needed))
    # Cap timeline length so we never ask for more frames than source can fill.
    max_out = src_needed / max(0.55, speed) if speed < 0.99 else src_needed
    if out_dur > max_out + 0.05:
        out_dur = max(0.05, max_out)

    clip_motion = (clip.motion_effect or default_motion or "hold").strip().lower()
    if clip_motion in ("", "none"):
        clip_motion = "hold"
    # Execute plan intensity as-is (no creative boost)
    intensity = float(getattr(clip, "motion_intensity", 1.0) or 1.0)
    intensity = max(0.5, min(1.55, intensity))

    parts: List[str] = [
        # Source window inside the filtergraph (do NOT use demuxer -t for slow-mo)
        f"trim=start={source_start:.4f}:duration={src_needed:.4f}",
        "setpts=PTS-STARTPTS",
    ]
    if abs(speed - 1.0) > 0.03:
        parts.append(f"setpts={1.0 / speed:.6f}*PTS")

    parts += [
        f"fps={fps}",
        f"scale={width}:{height}:force_original_aspect_ratio=decrease",
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2",
        "setsar=1",
        "format=yuv420p",
    ]
    motion = motion_effect_filter(
        clip_motion,
        width=width,
        height=height,
        fps=fps,
        duration=out_dur,
        intensity=intensity,
    )
    if motion:
        parts.append(motion)
    fx = visual_effects_filter(
        getattr(clip, "visual_effects", None) or [],
        width=width,
        height=height,
        duration=out_dur,
        intensity=intensity,
    )
    if fx:
        parts.append(fx)
    parts.append(
        f"fps={fps},format=yuv420p,setsar=1,"
        f"trim=duration={out_dur:.4f},setpts=PTS-STARTPTS"
    )
    fi = max(0.0, min(float(edge_fade_in or 0), out_dur * 0.35))
    fo = max(0.0, min(float(edge_fade_out or 0), out_dur * 0.35))
    if fi > 0.02:
        parts.append(f"fade=t=in:st=0:d={fi:.4f}:color=black")
    if fo > 0.02:
        parts.append(f"fade=t=out:st={max(0.0, out_dur - fo):.4f}:d={fo:.4f}:color=black")
    vf = ",".join(parts)

    cmd = [
        settings.ffmpeg_path,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(clip.path),
        "-an",
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-r",
        str(fps),
        "-t",
        f"{out_dur:.4f}",
        str(out_path),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        err = (exc.stderr or exc.stdout or str(exc))[-500:]
        raise RenderEngineError(f"Segment render failed: {err}") from exc
    if not out_path.is_file() or out_path.stat().st_size < 500:
        raise RenderEngineError(f"Segment render produced empty file: {out_path}")

    actual = _probe_media_duration(out_path)
    if actual > 0.05:
        return actual
    return out_dur


def build_filter_complex(
    clips: Sequence[RenderClip],
    *,
    width: int,
    height: int,
    fps: int,
    crossfade: float,
    fade_in: float,
    fade_out: float,
    has_music: bool,
    music_volume: float,
    music_input_index: Optional[int] = None,
    silence_input_index: Optional[int] = None,
    transition_type: str = "fade",
    motion_effect: str = "none",
    color_grade: Optional[Dict[str, Any]] = None,
    segments_prepared: bool = False,
    music_start: float = 0.0,
) -> tuple[str, str, str, float]:
    """
    Build filter_complex for clips + xfade + style look + music.

    When segments_prepared=True, inputs are already trimmed/motion-baked
    constant-fps files (source_start≈0) — only normalize + join.

    music_start: song time (seconds) aligned with packed video t=0
    (usually the first timeline clip's start / first beat).

    Returns (filter_complex, video_map_label, audio_map_label, output_duration).
    """
    from app.services.styles.filters import (
        color_grade_filter,
        motion_effect_filter,
        visual_effects_filter,
        xfade_transition_name,
    )
    from app.services.styles.presets import ColorGrade

    if not clips:
        raise RenderEngineError("No clips to render")

    default_xfade_name = xfade_transition_name(transition_type)
    filters: List[str] = []

    for i, clip in enumerate(clips):
        dur = max(0.05, float(clip.duration))
        if segments_prepared:
            # Pre-baked segment: force identical size/SAR for concat (motion
            # crop can leave SAR 4888:4887 → concat EINVAL -22).
            filters.append(
                f"[{i}:v]scale={width}:{height}:flags=bicubic,"
                f"setsar=1,fps={fps},format=yuv420p,setpts=PTS-STARTPTS[v{i}]"
            )
            continue

        filters.append(
            f"[{i}:v]trim=start={clip.source_start}:end={clip.source_end},"
            f"setpts=PTS-STARTPTS[vraw{i}]"
        )
        filters.append(_scale_pad_filter(width, height, fps, f"vraw{i}", f"vscaled{i}"))
        clip_motion = (clip.motion_effect or motion_effect or "hold").strip().lower()
        if clip_motion in ("", "none"):
            clip_motion = "hold"
        intensity = float(getattr(clip, "motion_intensity", 1.0) or 1.0)
        intensity = max(0.5, min(1.55, intensity))
        motion = motion_effect_filter(
            clip_motion,
            width=width,
            height=height,
            fps=fps,
            duration=dur,
            intensity=intensity,
        )
        label_after_motion = f"vmot{i}"
        if motion:
            filters.append(f"[vscaled{i}]{motion}[{label_after_motion}]")
        else:
            filters.append(f"[vscaled{i}]null[{label_after_motion}]")

        fx = visual_effects_filter(
            getattr(clip, "visual_effects", None) or [],
            width=width,
            height=height,
            duration=dur,
            intensity=intensity,
        )
        mid = f"vfx{i}"
        if fx:
            filters.append(f"[{label_after_motion}]{fx}[{mid}]")
        else:
            filters.append(f"[{label_after_motion}]null[{mid}]")

        filters.append(
            f"[{mid}]fps={fps},format=yuv420p,"
            f"trim=duration={dur:.4f},setpts=PTS-STARTPTS[v{i}]"
        )

    durations = [max(0.05, float(c.duration)) for c in clips]
    if segments_prepared and len(clips) > 1:
        # concat is reliable; multi-input / chained xfade drifts offsets and
        # freezes after ~2–3 clips (video ends early, audio keeps going).
        concat_in = "".join(f"[v{i}]" for i in range(len(clips)))
        filters.append(f"{concat_in}concat=n={len(clips)}:v=1:a=0[vcat]")
        current = "vcat"
        total = float(sum(durations))
    else:
        # Single-pass path (tests / unique short sources): xfade joins
        current = "v0"
        total = durations[0]
        for i in range(1, len(clips)):
            incoming = clips[i]
            t_name = incoming.transition or transition_type
            want_soft = (
                (t_name or "").lower() != "cut"
                and float(incoming.transition_duration or 0) > 0.08
            )
            if want_soft:
                cf = float(incoming.transition_duration or crossfade or 0.4)
                cf = min(cf, min(durations[i - 1], durations[i]) * 0.35)
                cf = max(0.08, min(cf, 0.9))
                if durations[i] <= cf + 0.15 or durations[i - 1] <= cf + 0.15:
                    cf = 0.04
                    xname = "fade"
                else:
                    xname = xfade_transition_name(t_name) if t_name else default_xfade_name
            else:
                cf = 0.04
                xname = "fade"
            offset = max(0.0, total - cf)
            out = f"vx{i}"
            filters.append(
                f"[{current}][v{i}]xfade=transition={xname}:duration={cf:.4f}:offset={offset:.4f}[{out}]"
            )
            current = out
            total = total + durations[i] - cf
    v_label = current

    # Style color grade on full timeline — SKIP when clips already have their own looks
    # (global grade was making every shot look the same)
    has_clip_fx = any(getattr(c, "visual_effects", None) for c in clips) or segments_prepared
    if color_grade and not has_clip_fx:
        grade = ColorGrade(**{
            k: color_grade.get(k, getattr(ColorGrade(), k))
            for k in (
                "contrast", "brightness", "saturation", "gamma",
                "rs", "gs", "bs", "vignette", "vignette_angle", "warm_tint",
                "soft_glow", "film_grain",
            )
        })
        filters.append(
            f"[{v_label}]{color_grade_filter(grade, per_clip_fx=False)}[vgraded]"
        )
        v_label = "vgraded"

    # Global fade in/out on video
    fade_filters = []
    fi = max(0.0, fade_in)
    fo = max(0.0, fade_out)
    if fi > 0:
        fade_filters.append(f"fade=t=in:st=0:d={fi:.4f}")
    if fo > 0 and total > fo:
        fade_filters.append(f"fade=t=out:st={max(0.0, total - fo):.4f}:d={fo:.4f}")
    if fade_filters:
        filters.append(f"[{v_label}]{','.join(fade_filters)}[vout]")
        v_out = "vout"
    else:
        v_out = v_label

    # Audio from music or silence — trim music from the same song time as clip 0
    if has_music and music_input_index is not None:
        audio_in = f"[{music_input_index}:a]"
        vol = music_volume
    elif silence_input_index is not None:
        audio_in = f"[{silence_input_index}:a]"
        vol = 1.0
    else:
        raise RenderEngineError("No audio input configured")

    t0 = max(0.0, float(music_start or 0.0))
    audio_chain = (
        f"{audio_in}atrim={t0:.4f}:{t0 + total:.4f},asetpts=PTS-STARTPTS,"
        f"volume={vol},aresample=48000[amusic]"
    )
    filters.append(audio_chain)

    afades = []
    if fi > 0:
        afades.append(f"afade=t=in:st=0:d={fi:.4f}")
    if fo > 0 and total > fo:
        afades.append(f"afade=t=out:st={max(0.0, total - fo):.4f}:d={fo:.4f}")
    if afades:
        filters.append(f"[amusic]{','.join(afades)}[aout]")
        a_out = "aout"
    else:
        a_out = "amusic"

    return ";".join(filters), v_out, a_out, total


def build_ffmpeg_command(
    clips: Sequence[RenderClip],
    output_path: str | Path,
    options: RenderOptions,
    encoder: Optional[VideoEncoder] = None,
    *,
    segments_prepared: bool = False,
) -> tuple[List[str], float, VideoEncoder]:
    """Construct the full FFmpeg argv list."""
    if options.width and options.height:
        width, height = options.width, options.height
    else:
        width, height = parse_resolution(options.resolution)
        # Vertical aspect for reel-style without explicit size
        if options.aspect_ratio == "9:16":
            width, height = height, width

    encoder = encoder or detect_best_encoder(prefer_gpu=options.prefer_gpu)
    bitrate = options.video_bitrate or target_bitrate(
        "3840x2160" if max(width, height) >= 2160 else "1920x1080"
    )

    for clip in clips:
        if not Path(clip.path).is_file():
            raise RenderEngineError(f"Clip file not found: {clip.path}")
        if clip.duration <= 0:
            raise RenderEngineError(f"Invalid clip duration for {clip.path}")

    has_music = bool(options.music_path and Path(options.music_path).is_file())
    # Hard cuts: force crossfade 0
    if (options.transition_type or "").lower() == "cut":
        crossfade = 0.0
    else:
        crossfade = max(0.0, options.crossfade_duration) if len(clips) > 1 else 0.0

    cmd: List[str] = [settings.ffmpeg_path, "-y", "-hide_banner"]

    if encoder.hwaccel:
        cmd += ["-hwaccel", encoder.hwaccel]

    # Prepared segments are unique short files — plain -i is correct and required.
    for clip in clips:
        cmd += ["-i", str(clip.path)]

    music_input_index = None
    silence_input_index = None
    if has_music:
        music_input_index = len(clips)
        cmd += ["-i", str(options.music_path)]
    else:
        silence_input_index = len(clips)
        cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]

    filter_complex, v_map, a_map, duration = build_filter_complex(
        clips,
        width=width,
        height=height,
        fps=options.fps,
        crossfade=crossfade,
        fade_in=options.fade_in,
        fade_out=options.fade_out,
        has_music=has_music,
        music_volume=options.music_volume,
        music_input_index=music_input_index,
        silence_input_index=silence_input_index,
        transition_type=options.transition_type,
        motion_effect=options.motion_effect,
        color_grade=options.color_grade,
        segments_prepared=segments_prepared,
        music_start=float(getattr(options, "music_start", 0.0) or 0.0),
    )

    cmd += [
        "-filter_complex", filter_complex,
        "-map", f"[{v_map}]",
        "-map", f"[{a_map}]",
        "-t", f"{duration:.4f}",
    ]
    cmd += encoder_args(encoder, crf=20, bitrate=bitrate)
    cmd += [
        "-c:a", "aac",
        "-b:a", options.audio_bitrate,
        "-movflags", "+faststart",
        "-pix_fmt", "yuv420p",
        str(output_path),
    ]
    return cmd, duration, encoder


ProgressCallback = Callable[[float], None]


def _parse_time_to_seconds(value: str) -> Optional[float]:
    # HH:MM:SS.xx or MM:SS.xx
    parts = value.split(":")
    try:
        if len(parts) == 3:
            h, m, s = parts
            return int(h) * 3600 + int(m) * 60 + float(s)
        if len(parts) == 2:
            m, s = parts
            return int(m) * 60 + float(s)
        return float(value)
    except ValueError:
        return None


def run_ffmpeg(
    cmd: List[str],
    *,
    total_duration: float,
    on_progress: Optional[ProgressCallback] = None,
    timeout: int = 3600 * 6,
) -> None:
    """Execute FFmpeg and optionally report progress from stderr time= lines."""
    logger.info("FFmpeg: %s", " ".join(cmd))
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            universal_newlines=True,
        )
    except FileNotFoundError as exc:
        raise RenderEngineError(
            f"FFmpeg not found at {settings.ffmpeg_path}. Install FFmpeg and ensure it is on PATH."
        ) from exc

    stderr_chunks: List[str] = []
    assert proc.stderr is not None
    time_re = re.compile(r"time=(\d+:\d+:\d+\.\d+|\d+:\d+\.\d+|\d+\.\d+)")

    try:
        for line in proc.stderr:
            stderr_chunks.append(line)
            if on_progress and total_duration > 0:
                m = time_re.search(line)
                if m:
                    t = _parse_time_to_seconds(m.group(1))
                    if t is not None:
                        on_progress(min(0.99, max(0.0, t / total_duration)))
        ret = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        raise RenderEngineError(f"FFmpeg timed out after {timeout}s")

    if ret != 0:
        full = "".join(stderr_chunks)
        # Prefer the real error lines over the long Input #N probe dump
        interesting = [
            ln.strip()
            for ln in full.splitlines()
            if ln.strip()
            and (
                ln.startswith("Error")
                or "failed" in ln.lower()
                or "Cannot" in ln
                or "not permitted" in ln.lower()
                or "Invalid" in ln
                or "Unknown" in ln
                or "do not match" in ln.lower()
                or "Failed to configure" in ln
            )
        ]
        summary = " | ".join(interesting[-6:]) if interesting else full[-400:]
        raise RenderEngineError(f"FFmpeg failed (exit {ret}): {summary}")

    if on_progress:
        on_progress(1.0)


def render_timeline(
    clips: Sequence[RenderClip],
    output_path: str | Path,
    options: Optional[RenderOptions] = None,
    *,
    on_progress: Optional[ProgressCallback] = None,
) -> RenderResult:
    """
    Render a list of trimmed clips into a single 1080p or 4K video.

    Two-pass: (1) bake each clip to a temp segment with motion/FX,
    (2) xfade-join segments + music/grade. Avoids FFmpeg dropping frames
    when motion filters share a graph with xfade on a shared source file.
    """
    options = options or RenderOptions()
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if options.width and options.height:
        width, height = options.width, options.height
    else:
        width, height = parse_resolution(options.resolution)
        if options.aspect_ratio == "9:16":
            width, height = height, width

    tmpdir = Path(tempfile.mkdtemp(prefix="aive_segs_"))
    # Write to a sibling temp file, then atomically replace — avoids torn MP4s
    # (multi-moov / black decode) when browsers or a prior generate hold the final path.
    partial_path = output_path.with_name(f".{output_path.stem}.partial{output_path.suffix}")
    prepared: List[RenderClip] = []
    duration = 0.0
    encoder: Optional[VideoEncoder] = None
    cmd: List[str] = []
    try:
        if partial_path.is_file():
            partial_path.unlink(missing_ok=True)

        n = max(1, len(clips))
        for i, clip in enumerate(clips):
            seg_path = tmpdir / f"seg_{i:03d}.mp4"
            # Soft transitions → edge fades on adjacent segments (concat-safe)
            edge_in = 0.0
            edge_out = 0.0
            if i > 0:
                prev_t = (clip.transition or "").lower()
                td = float(clip.transition_duration or 0)
                if prev_t not in ("cut", "") and td > 0.08:
                    edge_in = min(0.35, td)
            if i + 1 < len(clips):
                nxt = clips[i + 1]
                nxt_t = (nxt.transition or "").lower()
                td = float(nxt.transition_duration or 0)
                if nxt_t not in ("cut", "") and td > 0.08:
                    edge_out = min(0.35, td)
            actual_dur = _render_prepared_segment(
                clip,
                seg_path,
                width=width,
                height=height,
                fps=options.fps,
                default_motion=options.motion_effect or "hold",
                edge_fade_in=edge_in,
                edge_fade_out=edge_out,
            )
            prepared.append(
                RenderClip(
                    path=str(seg_path),
                    source_start=0.0,
                    source_end=max(0.05, float(actual_dur)),
                    transition=clip.transition,
                    transition_duration=clip.transition_duration,
                    motion_effect="none",
                    motion_intensity=1.0,
                    visual_effects=[],
                    playback_speed=1.0,
                    timeline_duration=max(0.05, float(actual_dur)),
                )
            )
            if on_progress:
                on_progress(min(0.45, (i + 1) / n * 0.45))

        join_progress: Optional[ProgressCallback] = None
        if on_progress:
            join_progress = lambda p: on_progress(0.45 + max(0.0, min(1.0, p)) * 0.55)

        cmd, duration, encoder = build_ffmpeg_command(
            prepared, partial_path, options, segments_prepared=True
        )

        try:
            run_ffmpeg(cmd, total_duration=duration, on_progress=join_progress)
        except RenderEngineError as exc:
            # Auto-fallback to CPU if a GPU encoder path failed
            if options.prefer_gpu and encoder.name != "libx264":
                logger.warning("GPU render failed (%s) — retrying with libx264", exc)
                detect_best_encoder.cache_clear()
                cpu_opts = RenderOptions(**{**options.__dict__, "prefer_gpu": False})
                cpu_enc = VideoEncoder("libx264", "h264", None, "CPU libx264")
                cmd, duration, encoder = build_ffmpeg_command(
                    prepared, partial_path, cpu_opts, encoder=cpu_enc, segments_prepared=True
                )
                run_ffmpeg(cmd, total_duration=duration, on_progress=join_progress)
            else:
                raise

        if not partial_path.is_file():
            raise RenderEngineError("FFmpeg completed but output file is missing")
        os.replace(partial_path, output_path)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
        if partial_path.is_file():
            partial_path.unlink(missing_ok=True)

    if not output_path.is_file():
        raise RenderEngineError("FFmpeg completed but output file is missing")

    assert encoder is not None
    return RenderResult(
        output_path=str(output_path),
        resolution=f"{width}x{height}",
        width=width,
        height=height,
        fps=options.fps,
        encoder=encoder.name,
        gpu_accelerated=encoder.name != "libx264",
        duration=round(duration, 3),
        file_size=output_path.stat().st_size,
        command=cmd,
    )


def clips_from_timeline_json(
    timeline: Dict[str, Any],
    video_paths: Dict[str, str],
    *,
    style_id: Optional[str] = None,
) -> List[RenderClip]:
    """
    Map timeline.json clips → RenderClip using videoId → file path lookup.

    Faithful execution only: reads motion / FX / transition / speed from the
    timeline document. Does **not** invent creative decisions (no variety
    stamping). Missing optional fields fall back to inert defaults.
    """
    del style_id  # retained for call-site compatibility; not used creatively
    raw = list(timeline.get("clips") or [])

    clips: List[RenderClip] = []
    for item in raw:
        video_id = item.get("videoId") or item.get("video_id")
        if not video_id:
            scene_id = str(item.get("sceneId") or "")
            if ":" in scene_id:
                video_id = scene_id.split(":", 1)[0]
        path = video_paths.get(str(video_id)) if video_id else None
        if not path:
            raise RenderEngineError(
                f"No source file for clip index={item.get('index')} videoId={video_id}"
            )

        src_start = float(item.get("sourceStart", item.get("source_start", 0)))
        src_end = float(item.get("sourceEnd", item.get("source_end", src_start)))
        transition = str(item.get("transition") or "cut")
        td = float(item.get("transitionDuration", item.get("transition_duration", 0)) or 0)
        motion = str(item.get("motionEffect") or item.get("motion_effect") or "hold")
        if motion.lower() in ("", "none"):
            motion = "hold"
        intensity = float(item.get("motionIntensity") or item.get("motion_intensity") or 1.0)
        if intensity <= 0:
            intensity = 1.0
        fx_raw = item.get("visualEffects") or item.get("visual_effects") or []
        if not isinstance(fx_raw, list):
            fx_raw = []
        fx = [
            str(x)
            for x in fx_raw
            if x
            and str(x).lower()
            in ("shake", "blur_ramp", "zoom_blur", "flash_white", "flash_warm", "soft_glow", "light_leak")
        ]
        speed = float(item.get("playbackSpeed") or item.get("playback_speed") or 1.0)
        if speed <= 0:
            speed = 1.0
        speed = max(0.5, min(2.0, speed))

        tl_dur = float(item.get("duration") or 0) or 0.0
        if tl_dur <= 0:
            tl_start = float(item.get("start") or item.get("timelineStart") or item.get("start_time") or 0)
            tl_end = float(item.get("end") or item.get("timelineEnd") or item.get("end_time") or 0)
            if tl_end > tl_start:
                tl_dur = tl_end - tl_start
        if tl_dur <= 0:
            tl_dur = max(0.05, src_end - src_start)

        # Keep source window length = beat-slot duration (for sync)
        src_end = src_start + tl_dur

        clips.append(
            RenderClip(
                path=path,
                source_start=src_start,
                source_end=src_end,
                transition=transition,
                transition_duration=td,
                motion_effect=motion,
                motion_intensity=round(intensity, 3),
                visual_effects=fx,
                playback_speed=speed,
                timeline_duration=tl_dur,
            )
        )
    return clips
