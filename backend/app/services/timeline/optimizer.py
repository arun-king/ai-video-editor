"""Timeline optimizer — select/trim scenes onto beat intervals with smooth pacing."""

from __future__ import annotations

from collections import deque
from dataclasses import replace
from typing import Deque, List, Sequence

from app.services.timeline.models import (
    BeatInterval,
    Scene,
    TimelineConfig,
    TimelineSegment,
)
from app.services.timeline.scoring import select_best_scene


def trim_scene_to_duration(scene: Scene, duration: float) -> tuple[float, float]:
    """
    Pick a source window inside the scene matching `duration`.
    Prefer the middle of high-quality scenes; clamp to scene bounds.
    """
    duration = min(duration, scene.duration)
    if duration >= scene.duration - 1e-6:
        return scene.start, scene.end

    # Center the window; bias slightly toward start for faces/smiles
    if scene.type in ("faces", "smiles") or "faces" in (scene.labels or []):
        src_start = scene.start
    else:
        spare = scene.duration - duration
        src_start = scene.start + spare * 0.35
    src_end = src_start + duration
    if src_end > scene.end:
        src_end = scene.end
        src_start = src_end - duration
    return round(src_start, 4), round(src_end, 4)


def _smooth_interval_duration(
    target: float,
    prev_duration: float | None,
    config: TimelineConfig,
) -> float:
    """Pull target duration toward previous clip to avoid pacing jumps."""
    target = max(config.min_clip_duration, min(config.max_clip_duration, target))
    if prev_duration is None or prev_duration <= 0:
        return target
    low = prev_duration / config.max_duration_jump_ratio
    high = prev_duration * config.max_duration_jump_ratio
    return max(low, min(high, target))


def _snap_end_to_beat_grid(
    start: float,
    desired_end: float,
    interval_end: float,
    beat_grid: Sequence[float],
) -> float:
    """Snap a shortened clip end onto the nearest beat still inside the interval."""
    if not beat_grid:
        return round(desired_end, 4)
    candidates = [t for t in beat_grid if start + 1e-4 < t <= interval_end + 1e-4]
    if not candidates:
        return round(min(desired_end, interval_end), 4)
    # Prefer the beat closest to desired_end without going past interval_end
    best = min(candidates, key=lambda t: abs(t - desired_end))
    return round(best, 4)


def merge_short_segments(
    segments: Sequence[TimelineSegment],
    *,
    min_duration: float,
) -> List[TimelineSegment]:
    """
    Fold clips shorter than min_duration into the previous clip so validation
    and render don't fail on leftover beat-grid crumbs.
    """
    if not segments:
        return []
    floor = max(0.35, min_duration)
    out: List[TimelineSegment] = [segments[0]]
    for seg in segments[1:]:
        if seg.duration + 1e-6 >= floor:
            out.append(seg)
            continue
        prev = out[-1]
        extra = max(0.0, seg.timeline_end - prev.timeline_end)
        # Extend previous timeline slot; grow source window by the same amount
        out[-1] = replace(
            prev,
            timeline_end=seg.timeline_end,
            beat_end=seg.timeline_end,
            source_end=round(prev.source_end + extra, 4),
        )
    # If the first clip itself is too short, merge forward into the next
    if len(out) >= 2 and out[0].duration + 1e-6 < floor:
        first, second = out[0], out[1]
        extra = max(0.0, second.timeline_start - first.timeline_start)
        out[1] = replace(
            second,
            timeline_start=first.timeline_start,
            beat_start=first.timeline_start,
            source_start=max(0.0, second.source_start - extra),
            transition="cut",
            transition_duration=0.0,
        )
        out = out[1:]
    return out


def optimize_timeline(
    scenes: Sequence[Scene],
    intervals: Sequence[BeatInterval],
    *,
    config: TimelineConfig | None = None,
    song_duration: float | None = None,
    default_transition: str = "cut",
    style_id: str | None = None,
    beat_grid: Sequence[float] | None = None,
) -> List[TimelineSegment]:
    """
    For each beat interval:
      determine story phase → eligible scenes → score → select → trim → append
    Enforces no adjacent duplicates and smooth pacing via duration smoothing.
    Assigns per-clip motion + transition variety driven by beat strength.
    """
    from app.services.styles.variety import pick_motion, pick_transition
    from app.services.styles.effects import pick_visual_effects

    config = config or TimelineConfig()
    if not scenes or not intervals:
        return []

    total = song_duration or (intervals[-1].end if intervals else 0.0)
    recent: Deque[str] = deque(maxlen=config.recent_history_size)
    scene_map = {s.id: Scene(**{**s.__dict__}) for s in scenes}
    scene_list = list(scene_map.values())

    segments: List[TimelineSegment] = []
    last_id: str | None = None
    prev_duration: float | None = None
    transition = default_transition or "cut"
    prev_motion: str | None = None
    prev_xfade: str | None = None
    prev_fx: tuple | None = None
    style_key = (style_id or "").strip().lower() or "luxury_wedding"
    grid = list(beat_grid or [])

    for interval in intervals:
        desired = _smooth_interval_duration(interval.duration, prev_duration, config)

        beat_start = interval.start
        beat_end = interval.end
        if desired < interval.duration - 1e-6:
            # Shorten toward preferred — but stay on the beat grid
            beat_end = _snap_end_to_beat_grid(
                beat_start, beat_start + desired, interval.end, grid
            )
        duration = round(beat_end - beat_start, 4)
        if duration <= 0:
            continue

        best, score, phase = select_best_scene(
            scene_list,
            timeline_time=beat_start,
            song_duration=total,
            interval_duration=duration,
            recent_ids=list(recent),
            last_scene_id=last_id,
            config=config,
        )
        if best is None:
            continue

        use_duration = min(duration, best.duration)
        if use_duration < config.min_clip_duration * 0.5:
            continue
        if use_duration < duration - 1e-6:
            beat_end = _snap_end_to_beat_grid(
                beat_start, beat_start + use_duration, beat_end, grid
            )
            duration = round(beat_end - beat_start, 4)
            use_duration = min(duration, best.duration)

        src_start, src_end = trim_scene_to_duration(best, use_duration)

        strength = float(interval.strength or 1.0)
        # Motion intensity scales with musical energy (0.7–1.55)
        intensity = round(max(0.7, min(1.55, 0.55 + 0.5 * strength)), 3)

        motion = pick_motion(
            style_id=style_key,
            index=len(segments),
            story_phase=phase,
            beat_strength=strength,
            previous=prev_motion,
            scene_type=best.type,
            labels=best.labels,
        )
        fx_list = pick_visual_effects(
            style_id=style_key,
            index=len(segments),
            story_phase=phase,
            beat_strength=strength,
            scene_type=best.type,
            labels=best.labels,
            previous=prev_fx,
        )
        if len(segments) == 0:
            clip_transition, td = "cut", 0.0
        else:
            clip_transition, td = pick_transition(
                style_id=style_key,
                index=len(segments),
                story_phase=phase,
                beat_strength=strength,
                previous=prev_xfade,
            )
            # Strong beats always hard-cut for music sync (except soft romantic outro)
            if strength >= 1.25 and not (style_key == "romantic" and phase == "outro"):
                clip_transition, td = "cut", 0.0
            elif transition in ("crossfade", "dissolve") and strength >= 1.55:
                if style_key not in ("romantic", "luxury_wedding"):
                    clip_transition, td = "cut", 0.0

        tl_start = round(beat_start, 4)
        tl_end = round(beat_end, 4)
        if segments and abs(tl_start - segments[-1].timeline_end) > 1e-3:
            gap = tl_start - segments[-1].timeline_end
            if gap > 0:
                # Extend previous clip to the next beat — never shift next clip off-grid
                prev = segments[-1]
                new_tl_end = tl_start
                new_src_span = max(0.05, new_tl_end - prev.timeline_start)
                segments[-1] = replace(
                    prev,
                    timeline_end=new_tl_end,
                    beat_end=new_tl_end,
                    source_end=round(prev.source_start + new_src_span, 4),
                )
            elif gap < 0:
                # Overlap: trim previous back to this beat start
                prev = segments[-1]
                new_src_span = max(0.05, tl_start - prev.timeline_start)
                segments[-1] = replace(
                    prev,
                    timeline_end=tl_start,
                    beat_end=tl_start,
                    source_end=round(prev.source_start + new_src_span, 4),
                )
        # Skip crumbs that would fail the duration floor — fold into previous
        if segments and (tl_end - tl_start) + 1e-6 < config.min_clip_duration * 0.5:
            prev = segments[-1]
            extra = max(0.0, tl_end - prev.timeline_end)
            segments[-1] = replace(
                prev,
                timeline_end=tl_end,
                beat_end=tl_end,
                source_end=round(prev.source_end + extra, 4),
            )
            prev_duration = segments[-1].duration
            continue

        seg = TimelineSegment(
            scene_id=best.id,
            source_start=src_start,
            source_end=src_end,
            timeline_start=tl_start,
            timeline_end=tl_end,
            beat_start=tl_start,
            beat_end=tl_end,
            transition=clip_transition,
            transition_duration=td,
            motion_effect=motion,
            motion_intensity=intensity,
            visual_effects=list(fx_list),
            beat_strength=round(strength, 4),
            score=round(score, 4),
            story_phase=phase,
            video_id=best.video_id,
            labels=list(best.labels or []),
        )
        segments.append(seg)

        best.used_count += 1
        recent.appendleft(best.id)
        last_id = best.id
        prev_duration = seg.duration
        prev_motion = motion
        prev_xfade = clip_transition
        prev_fx = tuple(fx_list)

    return merge_short_segments(
        segments,
        min_duration=config.min_clip_duration * 0.5,
    )
