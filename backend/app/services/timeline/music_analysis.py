"""Music analysis — convert beat timestamps into editable intervals + sections."""

from __future__ import annotations

from typing import List, Sequence

from app.services.timeline.models import Beat, BeatInterval, TimelineConfig


def beats_from_timestamps(
    timestamps: Sequence[float],
    *,
    strengths: Sequence[float] | None = None,
    song_duration: float | None = None,
    sections: Sequence[dict] | None = None,
) -> List[Beat]:
    """Build Beat objects from raw timestamps (seconds), optionally with structure."""
    ts = sorted(float(t) for t in timestamps if t is not None and t >= 0)
    if not ts:
        return []

    duration = song_duration if song_duration and song_duration > ts[-1] else (ts[-1] + 2.0)
    if sections:
        from app.services.music_structure_service import annotate_beats_with_structure

        return annotate_beats_with_structure(ts, strengths, sections, song_duration=duration)

    beats: List[Beat] = []
    for i, t in enumerate(ts):
        strength = float(strengths[i]) if strengths and i < len(strengths) else 1.0
        progress = t / duration if duration > 0 else 0.0
        if progress < 0.08:
            section = "intro"
        elif progress < 0.28:
            section = "verse"
        elif progress < 0.38:
            section = "pre-chorus"
        elif progress < 0.55:
            section = "chorus"
        elif progress < 0.68:
            section = "bridge"
        elif progress < 0.82:
            section = "drop"
        else:
            section = "outro"
        beats.append(Beat(id=i, timestamp=round(t, 4), strength=strength, section=section))
    return beats


def story_phase_for_time(t: float, total: float, config: TimelineConfig) -> str:
    if total <= 0:
        return "rising"
    p = t / total
    if p < config.intro_end:
        return "intro"
    if p < config.rising_end:
        return "rising"
    if p < config.climax_end:
        return "climax"
    return "outro"


def build_beat_intervals(
    beats: Sequence[Beat],
    *,
    config: TimelineConfig,
    song_duration: float | None = None,
) -> List[BeatInterval]:
    """
    Group consecutive beats into clip-sized intervals within
    [min_clip_duration, max_clip_duration], targeting preferred_clip_duration.
    """
    if len(beats) < 2:
        return []

    end_bound = song_duration if song_duration else beats[-1].timestamp
    intervals: List[BeatInterval] = []
    i = 0
    idx = 0

    while i < len(beats) - 1:
        start_beat = beats[i]
        start = start_beat.timestamp
        j = i + 1
        # Grow until we reach preferred duration, without exceeding max
        while j < len(beats):
            candidate_end = beats[j].timestamp
            dur = candidate_end - start
            if dur >= config.preferred_clip_duration:
                break
            if dur >= config.max_clip_duration:
                break
            j += 1

        # If still too short and more beats remain, take one more if under max
        if j < len(beats):
            end = beats[j].timestamp
        else:
            end = max(end_bound, start + config.min_clip_duration)

        duration = end - start
        # Skip tiny leftover gaps
        if duration < config.min_clip_duration * 0.5:
            break

        # Clamp duration into configurable window while staying on beat grid
        if duration > config.max_clip_duration and j <= len(beats):
            # Walk back to last beat within max
            k = min(j, len(beats) - 1)
            while k > i + 1 and (beats[k].timestamp - start) > config.max_clip_duration:
                k -= 1
            j = k
            end = beats[j].timestamp
            duration = end - start

        # If still over max (single step larger than max), accept the single beat step
        if duration <= 0:
            break

        beat_ids = [beats[x].id for x in range(i, min(j + 1, len(beats)))]
        strengths = [beats[x].strength for x in range(i, min(j + 1, len(beats)))]
        intervals.append(
            BeatInterval(
                index=idx,
                start=round(start, 4),
                end=round(end, 4),
                duration=round(max(0.0, end - start), 4),
                beat_ids=beat_ids,
                section=start_beat.section,
                strength=max(strengths) if strengths else 1.0,
            )
        )
        idx += 1
        i = j  # next interval starts at this beat (cut on beat)

    return intervals
