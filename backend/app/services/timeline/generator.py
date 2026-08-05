"""
Timeline generator facade — orchestrates music analysis → scoring → optimize → validate → export.

Implements the approved Intelligent Timeline Generation Algorithm:
  1. Analyze beats and music sections
  2. Score / use scored scenes (highlights)
  3. For each beat interval, gather eligible scenes
  4. Weighted scoring (highlight, emotion, motion, freshness, story fit)
  5. Reject recently used / adjacent duplicates
  6. Select highest ranked candidate
  7. Trim to beat interval (configurable durations)
  8. Validate pacing, diversity, beat alignment
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from app.core.config import settings
from app.services.timeline.export import export_timeline_json, segments_to_dict
from app.services.timeline.models import Scene, TimelineConfig, TimelineSegment
from app.services.timeline.music_analysis import beats_from_timestamps, build_beat_intervals
from app.services.timeline.optimizer import optimize_timeline
from app.services.timeline.validation import TimelineValidationError, validate_timeline

logger = logging.getLogger(__name__)


class TimelineGeneratorError(Exception):
    """Raised when timeline generation cannot complete."""


def scenes_from_highlights(highlights_payload: dict) -> List[Scene]:
    """
    Convert highlight-detection result (or all_scenes_scored) into Scene objects.

    Maps existing highlight module fields onto Story Planner inputs:
      quality_score → highlight + visual_quality
      signals.motion / dancing → motion
      emotions / signals.smiles → emotion + emotions confidences
      face_count_avg / signals.faces → face_count + labels
      signals.camera_movement → camera_movement
    """
    rows = highlights_payload.get("all_scenes_scored") or highlights_payload.get("highlights") or []
    video_id = highlights_payload.get("video_id")
    scenes: List[Scene] = []
    for row in rows:
        signals = row.get("signals") or {}
        emotions_raw = dict(row.get("emotions") or {})
        labels = list(row.get("labels") or [])
        stype = labels[0] if labels else "general"
        # Aggregate scalar emotion prefers multi-class when present
        if emotions_raw:
            emotion = max(
                float(emotions_raw.get("happy") or 0.0),
                float(emotions_raw.get("emotional") or 0.0),
                float(emotions_raw.get("romantic") or 0.0),
                float(emotions_raw.get("celebration") or 0.0) * 0.85,
                float(emotions_raw.get("excited") or 0.0) * 0.75,
            )
            emotion = max(emotion, float(signals.get("smiles") or 0.0))
        else:
            emotion = float(signals.get("smiles") or 0.0)
        motion = float(signals.get("motion") or 0.0)
        motion = max(motion, float(signals.get("dancing") or 0.0))
        quality = float(row.get("quality_score") or 0.0)
        face_count = float(row.get("face_count_avg") or 0.0)
        if face_count <= 0 and float(signals.get("faces") or 0.0) > 0:
            face_count = float(signals.get("faces") or 0.0) * 2.0
        camera_movement = float(signals.get("camera_movement") or 0.0)
        vision = {k: float(v) for k, v in (row.get("vision") or {}).items()}
        idx = row.get("scene_index", len(scenes))
        scene_id = f"{video_id}:{idx}" if video_id else str(idx)
        scenes.append(
            Scene(
                id=scene_id,
                start=float(row.get("start_time", 0.0)),
                end=float(row.get("end_time", 0.0)),
                duration=float(
                    row.get("duration")
                    or max(0.0, float(row.get("end_time", 0)) - float(row.get("start_time", 0)))
                ),
                highlight=quality,
                motion=motion,
                emotion=emotion,
                type=stype,
                used_count=0,
                video_id=str(video_id) if video_id else None,
                labels=labels,
                face_count=face_count,
                camera_movement=camera_movement,
                visual_quality=quality,
                emotions={k: float(emotions_raw.get(k, 0.0) or 0.0) for k in (
                    "happy", "romantic", "emotional", "calm", "celebration", "excited"
                )} if emotions_raw else {},
                vision_signals=vision,
            )
        )
    return scenes


def scenes_from_scene_detection(scene_payload: dict, *, video_id: str | None = None) -> List[Scene]:
    """Convert PySceneDetect result into Scene objects (uniform highlight)."""
    scenes: List[Scene] = []
    for row in scene_payload.get("scenes") or []:
        start = float(row.get("start_time", 0.0))
        end = float(row.get("end_time", 0.0))
        scenes.append(
            Scene(
                id=str(row.get("index", len(scenes))),
                start=start,
                end=end,
                duration=float(row.get("duration") or max(0.0, end - start)),
                highlight=0.5,
                motion=0.3,
                emotion=0.3,
                type="general",
                video_id=video_id,
            )
        )
    return scenes


def expand_scenes_for_coverage(
    scenes: Sequence[Scene],
    *,
    target_count: int,
    window_duration: float,
) -> List[Scene]:
    """
    Slice long / scarce scenes into unique windows so beat intervals can
    avoid adjacent duplicates on short single-shot videos.
    """
    if not scenes:
        return []

    target_count = max(1, target_count)
    # Already have enough distinct scenes for diversity — leave them alone
    min_needed = max(2, int(__import__("math").ceil(target_count * 0.4)))
    if len(scenes) >= min_needed:
        return list(scenes)

    win = max(0.6, float(window_duration) or 2.0)
    expanded: List[Scene] = []

    for scene in scenes:
        usable = max(scene.duration, 0.0)
        if usable < 0.4:
            continue

        # Number of distinct windows we can carve out
        if usable <= win * 1.15:
            n = max(1, min(target_count, max(2, int(usable / max(0.45, win * 0.4)))))
        else:
            step = max(win * 0.45, 0.4)
            n = int((usable - win) / step) + 1
            n = max(2, min(n, max(target_count, 6)))

        # Cap windows per scene so we don't explode
        n = min(n, 24)

        for i in range(n):
            slice_len = min(win, usable)
            if n == 1:
                start = scene.start
            else:
                max_start = scene.end - slice_len
                if max_start <= scene.start:
                    start = scene.start
                else:
                    start = scene.start + (max_start - scene.start) * (i / (n - 1))
            end = min(scene.end, start + slice_len)
            if end - start < 0.35:
                continue
            expanded.append(
                Scene(
                    id=f"{scene.id}:w{i}",
                    start=round(start, 4),
                    end=round(end, 4),
                    duration=round(end - start, 4),
                    highlight=max(0.05, scene.highlight * (1.0 - 0.015 * i)),
                    motion=scene.motion,
                    emotion=scene.emotion,
                    type=scene.type,
                    used_count=0,
                    video_id=scene.video_id,
                    labels=list(scene.labels or []),
                    face_count=getattr(scene, "face_count", 0.0),
                    camera_movement=getattr(scene, "camera_movement", 0.0),
                    visual_quality=getattr(scene, "visual_quality", 0.0),
                    emotions=dict(getattr(scene, "emotions", None) or {}),
                )
            )

    return expanded if expanded else list(scenes)


def generate_timeline(
    *,
    beat_timestamps: Sequence[float],
    scenes: Sequence[Scene],
    config: TimelineConfig | None = None,
    song_duration: float | None = None,
    beat_strengths: Sequence[float] | None = None,
    validate: bool = True,
    enforce_pacing: bool = True,
    default_transition: str = "cut",
    style_id: str | None = None,
) -> List[TimelineSegment]:
    """
    Core algorithm entry point.
    Returns beat-aligned timeline segments.
    """
    config = config or TimelineConfig()
    if not beat_timestamps:
        raise TimelineGeneratorError("beat_timestamps are required")
    if not scenes:
        raise TimelineGeneratorError("at least one scene is required")

    beats = beats_from_timestamps(
        beat_timestamps,
        strengths=beat_strengths,
        song_duration=song_duration,
    )
    if len(beats) < 2:
        raise TimelineGeneratorError("need at least 2 beats to form intervals")

    duration = song_duration or max(beats[-1].timestamp, max(s.end for s in scenes))
    intervals = build_beat_intervals(beats, config=config, song_duration=duration)
    if not intervals:
        raise TimelineGeneratorError("no beat intervals could be formed — check clip duration config")

    working_scenes = expand_scenes_for_coverage(
        scenes,
        target_count=len(intervals),
        # Windows must cover the longest allowed beat interval or gaps appear
        window_duration=max(config.preferred_clip_duration, config.max_clip_duration),
    )

    segments = optimize_timeline(
        working_scenes,
        intervals,
        config=config,
        song_duration=duration,
        default_transition=default_transition,
        style_id=style_id,
        beat_grid=[b.timestamp for b in beats],
    )
    if not segments:
        raise TimelineGeneratorError("optimizer produced an empty timeline")

    if validate:
        try:
            validate_timeline(
                segments,
                config,
                enforce_pacing=enforce_pacing,
                enforce_diversity=True,
                available_scene_count=len(working_scenes),
            )
        except TimelineValidationError as exc:
            # Soft-fail non-fatal style: pacing jumps, short leftover crumbs, sparse diversity
            soft_tokens = ("pacing jump", "below floor", "low diversity", "adjacent duplicate")
            soft_only = all(any(t in e for t in soft_tokens) for e in exc.errors)
            pacing_only = all("pacing jump" in e for e in exc.errors)
            diversity_only = all("low diversity" in e or "adjacent duplicate" in e for e in exc.errors)
            floor_only = all("below floor" in e for e in exc.errors)
            if floor_only or (soft_only and any("below floor" in e for e in exc.errors)):
                logger.warning("Duration floor soft-warnings (merged leftovers): %s", exc.errors)
                # Re-merge then accept if only soft issues remain
                from app.services.timeline.optimizer import merge_short_segments

                segments = merge_short_segments(
                    segments, min_duration=config.min_clip_duration * 0.5
                )
                try:
                    validate_timeline(
                        segments,
                        config,
                        enforce_pacing=False,
                        enforce_diversity=len(working_scenes) > 3,
                        available_scene_count=len(working_scenes),
                    )
                except TimelineValidationError as exc2:
                    soft2 = all(any(t in e for t in soft_tokens) for e in exc2.errors)
                    if soft2:
                        logger.warning("Accepting timeline with soft warnings: %s", exc2.errors)
                    else:
                        raise TimelineGeneratorError(str(exc2)) from exc2
            elif pacing_only and enforce_pacing:
                logger.warning("Pacing soft-warnings: %s", exc.errors)
                validate_timeline(
                    segments,
                    config,
                    enforce_pacing=False,
                    enforce_diversity=True,
                    available_scene_count=len(working_scenes),
                )
            elif diversity_only and len(working_scenes) <= 3:
                # Extremely short / single-shot source — accept best-effort edit
                logger.warning("Relaxed diversity for sparse scenes: %s", exc.errors)
            else:
                raise TimelineGeneratorError(str(exc)) from exc

    return segments


def generate_timeline_json(
    *,
    beat_timestamps: Sequence[float],
    scenes: Sequence[Scene],
    output_path: str | Path | None = None,
    config: TimelineConfig | None = None,
    song_duration: float | None = None,
    beat_strengths: Sequence[float] | None = None,
    metadata: Optional[Dict[str, Any]] = None,
    validate: bool = True,
    default_transition: str = "cut",
    style: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Generate timeline and optionally write timeline.json.
    Returns the JSON-serializable dict.
    """
    config = config or TimelineConfig()
    style_id = (style or {}).get("id") if style else None
    segments = generate_timeline(
        beat_timestamps=beat_timestamps,
        scenes=scenes,
        config=config,
        song_duration=song_duration,
        beat_strengths=beat_strengths,
        validate=validate,
        default_transition=default_transition,
        style_id=style_id,
    )
    payload = segments_to_dict(
        segments, config=config, metadata=metadata, style=style
    )
    if output_path is not None:
        export_timeline_json(
            segments, output_path, config=config, metadata=metadata, style=style
        )
    return payload


def default_timeline_path(project_id: str) -> Path:
    return Path(settings.upload_dir) / "timelines" / str(project_id) / "timeline.json"
