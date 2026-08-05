"""Validation engine — pacing, diversity, beat alignment."""

from __future__ import annotations

from typing import List, Sequence

from app.services.timeline.models import TimelineConfig, TimelineSegment


class TimelineValidationError(Exception):
    """Raised when a generated timeline violates hard constraints."""

    def __init__(self, errors: List[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


def validate_beat_alignment(segments: Sequence[TimelineSegment], tolerance: float = 1e-3) -> List[str]:
    errors = []
    for i, seg in enumerate(segments):
        if abs(seg.timeline_start - seg.beat_start) > tolerance:
            errors.append(f"segment[{i}] timeline_start not beat-aligned")
        if abs(seg.timeline_end - seg.beat_end) > tolerance:
            errors.append(f"segment[{i}] timeline_end not beat-aligned")
        if i > 0 and abs(seg.timeline_start - segments[i - 1].timeline_end) > tolerance:
            errors.append(f"segment[{i}] has gap/overlap with previous")
    return errors


def validate_no_adjacent_duplicates(segments: Sequence[TimelineSegment]) -> List[str]:
    errors = []
    for i in range(1, len(segments)):
        if segments[i].scene_id == segments[i - 1].scene_id:
            errors.append(
                f"adjacent duplicate scene_id={segments[i].scene_id} at segments {i-1}/{i}"
            )
    return errors


def validate_clip_durations(
    segments: Sequence[TimelineSegment],
    config: TimelineConfig,
    *,
    soft: bool = True,
) -> List[str]:
    """
    Check clip durations against config.
    soft=True → warnings only for slight overshoot; hard fails if duration <= 0.
    """
    errors = []
    for i, seg in enumerate(segments):
        d = seg.duration
        if d <= 0:
            errors.append(f"segment[{i}] has non-positive duration")
            continue
        # Hard fail only for tiny crumbs; style floors are soft (optimizer merges them)
        if d + 1e-6 < 0.35:
            errors.append(f"segment[{i}] duration {d:.3f}s below floor")
        elif d + 1e-6 < config.min_clip_duration * 0.5:
            # Soft style floor — generator may soft-accept after merge
            if i < len(segments) - 1:  # last clip can be a song leftover
                errors.append(f"segment[{i}] duration {d:.3f}s below floor")
        if not soft and d - 1e-6 > config.max_clip_duration:
            errors.append(f"segment[{i}] duration {d:.3f}s above max_clip_duration")
    return errors


def validate_smooth_pacing(
    segments: Sequence[TimelineSegment],
    config: TimelineConfig,
) -> List[str]:
    """Flag abrupt duration jumps between consecutive clips."""
    errors = []
    ratio_limit = config.max_duration_jump_ratio
    for i in range(1, len(segments)):
        prev_d = segments[i - 1].duration
        cur_d = segments[i].duration
        if prev_d <= 0 or cur_d <= 0:
            continue
        jump = max(prev_d / cur_d, cur_d / prev_d)
        if jump > ratio_limit + 1e-6:
            errors.append(
                f"pacing jump at segments {i-1}/{i}: {prev_d:.2f}s → {cur_d:.2f}s "
                f"(ratio {jump:.2f} > {ratio_limit})"
            )
    return errors


def validate_diversity(
    segments: Sequence[TimelineSegment],
    min_unique_ratio: float = 0.4,
    *,
    available_scene_count: int | None = None,
) -> List[str]:
    if not segments:
        return ["timeline is empty"]
    unique = {s.scene_id for s in segments}
    ratio = len(unique) / len(segments)

    # Scale expectation to how many unique windows we actually have
    required = min_unique_ratio
    if available_scene_count is not None and available_scene_count > 0:
        # Can't demand more uniqueness than the pool can provide
        pool_ratio = available_scene_count / len(segments)
        required = min(min_unique_ratio, max(0.12, pool_ratio * 0.85))
        if available_scene_count <= 2:
            required = min(required, 0.2)

    if len(segments) >= 3 and ratio < required:
        return [f"low diversity: unique_ratio={ratio:.2f} < {required:.2f}"]
    return []


def validate_timeline(
    segments: Sequence[TimelineSegment],
    config: TimelineConfig,
    *,
    enforce_pacing: bool = True,
    enforce_diversity: bool = True,
    available_scene_count: int | None = None,
) -> None:
    errors: List[str] = []
    errors.extend(validate_beat_alignment(segments))
    if config.forbid_adjacent_duplicate:
        errors.extend(validate_no_adjacent_duplicates(segments))
    errors.extend(validate_clip_durations(segments, config, soft=True))
    if enforce_pacing:
        errors.extend(validate_smooth_pacing(segments, config))
    if enforce_diversity:
        errors.extend(
            validate_diversity(
                segments,
                available_scene_count=available_scene_count,
            )
        )
    if errors:
        raise TimelineValidationError(errors)
