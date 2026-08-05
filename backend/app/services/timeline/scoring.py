"""Candidate scoring — weighted rank of scenes for a beat interval."""

from __future__ import annotations

from typing import Iterable, List, Sequence, Set

from app.services.timeline.models import Scene, TimelineConfig
from app.services.timeline.music_analysis import story_phase_for_time


def freshness_score(scene: Scene, recent_ids: Sequence[str], history_size: int) -> float:
    """1.0 = never used recently; decays with use count and recent presence."""
    if scene.id in recent_ids:
        # Position in recent window (0 = most recent)
        pos = list(recent_ids).index(scene.id)
        return max(0.0, 0.15 * pos)
    base = 1.0 / (1.0 + 0.35 * scene.used_count)
    return min(1.0, base)


def story_fit_score(scene: Scene, phase: str, config: TimelineConfig) -> float:
    """Match scene type/energy to cinematic story phase."""
    labels = set(scene.labels or [])
    stype = (scene.type or "general").lower()
    score = 0.5

    if phase == "intro":
        if stype in ("faces", "smiles") or "faces" in labels:
            score += config.intro_face_bonus
        if scene.emotion >= 0.4:
            score += 0.1
        if scene.motion > 0.7:
            score -= 0.1  # prefer calmer opens
    elif phase == "rising":
        score += 0.1 * scene.highlight
        score += 0.05 * scene.motion
    elif phase == "climax":
        score += config.climax_motion_bonus * scene.motion
        if stype in ("dancing", "motion") or "dancing" in labels:
            score += 0.15
        score += 0.1 * scene.highlight
    elif phase == "outro":
        if stype in ("faces", "smiles", "ambient") or "smiles" in labels:
            score += 0.15
        if scene.motion > 0.75:
            score -= 0.1

    return max(0.0, min(1.0, score))


def score_candidate(
    scene: Scene,
    *,
    phase: str,
    recent_ids: Sequence[str],
    config: TimelineConfig,
) -> float:
    """Weighted score: highlight, emotion, motion, freshness, story fit."""
    fresh = freshness_score(scene, recent_ids, config.recent_history_size)
    fit = story_fit_score(scene, phase, config)
    return (
        config.weight_highlight * max(0.0, min(1.0, scene.highlight))
        + config.weight_emotion * max(0.0, min(1.0, scene.emotion))
        + config.weight_motion * max(0.0, min(1.0, scene.motion))
        + config.weight_freshness * fresh
        + config.weight_story_fit * fit
    )


def filter_eligible(
    scenes: Iterable[Scene],
    *,
    interval_duration: float,
    recent_ids: Sequence[str],
    last_scene_id: str | None,
    config: TimelineConfig,
) -> List[Scene]:
    """Remove invalid / recently used / adjacent-duplicate scenes."""
    banned: Set[str] = set(recent_ids[: config.recent_history_size])
    eligible: List[Scene] = []
    for scene in scenes:
        if scene.duration < min(interval_duration, config.min_clip_duration) * 0.5:
            # Scene too short to fill meaningful portion
            continue
        if config.forbid_adjacent_duplicate and last_scene_id and scene.id == last_scene_id:
            continue
        if scene.id in banned:
            continue
        eligible.append(scene)
    return eligible


def select_best_scene(
    scenes: Sequence[Scene],
    *,
    timeline_time: float,
    song_duration: float,
    interval_duration: float,
    recent_ids: Sequence[str],
    last_scene_id: str | None,
    config: TimelineConfig,
) -> tuple[Scene | None, float, str]:
    """
    Gather eligible scenes, score, return (best_scene, score, story_phase).
    Falls back to relaxing recent ban if nothing eligible.
    """
    phase = story_phase_for_time(timeline_time, song_duration, config)
    eligible = filter_eligible(
        scenes,
        interval_duration=interval_duration,
        recent_ids=recent_ids,
        last_scene_id=last_scene_id,
        config=config,
    )
    if not eligible:
        # Relax history ban but still forbid adjacent duplicate
        eligible = filter_eligible(
            scenes,
            interval_duration=interval_duration,
            recent_ids=[],
            last_scene_id=last_scene_id,
            config=config,
        )
    if not eligible:
        # Last resort: allow any scene long enough (may repeat if only one scene)
        eligible = [s for s in scenes if s.duration >= config.min_clip_duration * 0.5]
        if config.forbid_adjacent_duplicate and last_scene_id and len(eligible) > 1:
            eligible = [s for s in eligible if s.id != last_scene_id]

    if not eligible:
        return None, 0.0, phase

    ranked = sorted(
        (
            (score_candidate(s, phase=phase, recent_ids=recent_ids, config=config), s)
            for s in eligible
        ),
        key=lambda x: x[0],
        reverse=True,
    )
    best_score, best = ranked[0]
    return best, best_score, phase
