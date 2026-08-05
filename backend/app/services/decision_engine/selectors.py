"""Decision selectors — transition, motion, effects, duration, grade."""

from __future__ import annotations

import random
from typing import Dict, List, Optional, Sequence, Tuple

from app.services.decision_engine.history import (
    EditHistory,
    duration_band,
    filter_effects,
    filter_motions,
    filter_transitions,
    weighted_choice,
)
from app.services.decision_engine.models import (
    CameraMotionDecision,
    ClipAnalysis,
    ColorGradeDecision,
    EffectDecision,
    TransitionDecision,
)
from app.services.decision_engine.profiles import StyleProfile
from app.services.decision_engine.shared.catalogs import TRANSITION_CATALOG

# Alias kept so legacy callers / tests that poke selectors._TRANSITIONS still work.
_TRANSITIONS: Dict[str, List[Tuple[str, float]]] = TRANSITION_CATALOG


def decide_transition(
    analysis: ClipAnalysis,
    profile: StyleProfile,
    history: EditHistory,
    *,
    is_first: bool,
    rng: random.Random,
) -> TransitionDecision:
    if is_first:
        return TransitionDecision(
            category="none",
            name="none",
            duration_sec=0.0,
            reasons=["first_clip"],
        )

    candidates: List[Tuple[str, str, float]] = []
    for cat in profile.transition_categories:
        for name, dur in _TRANSITIONS.get(cat, [("hard_cut", 0.0)]):
            candidates.append((cat, name, dur))

    # Context bias
    prefer_hard = (
        analysis.music.near_drop
        or analysis.music.beat_strength >= profile.hard_cut_beat_threshold
        or analysis.scores.energy >= 0.7
    )
    prefer_soft = (
        analysis.scores.emotion >= 0.65
        or analysis.story.romantic >= 0.6
        or analysis.music.section in ("outro", "bridge")
        or profile.soft_crossfade >= 0.8
    )

    filtered = filter_transitions(candidates, history)
    weights: List[float] = []
    for cat, name, _dur in filtered:
        w = 1.0
        if prefer_hard and name in ("hard_cut", "flash_cut", "whip_pan"):
            w += 2.2
        if prefer_soft and name in ("crossfade", "dissolve", "fade_to_black", "soft_cut"):
            w += 2.0 + profile.soft_crossfade
        if profile.sync_mode == "strict" and name == "hard_cut":
            w += 1.2
        if profile.sync_mode == "loose" and name in ("crossfade", "dissolve"):
            w += 1.0
        weights.append(w)

    idx = 0
    total = sum(weights) or 1.0
    r = rng.random() * total
    acc = 0.0
    for i, w in enumerate(weights):
        acc += w
        if r <= acc:
            idx = i
            break
    cat, name, dur = filtered[idx]

    reasons = []
    if prefer_hard:
        reasons.append("strong_beat_or_energy")
    if prefer_soft:
        reasons.append("emotional_or_romantic")
    reasons.append(f"profile:{profile.id}")
    reasons.append(f"section:{analysis.music.section}")

    return TransitionDecision(category=cat, name=name, duration_sec=dur, reasons=reasons)


def decide_motion(
    analysis: ClipAnalysis,
    profile: StyleProfile,
    history: EditHistory,
    *,
    phase: str,
    rng: random.Random,
) -> CameraMotionDecision:
    palette = list(profile.motion_palette)
    candidates = filter_motions(palette, history)

    lo, hi = profile.motion_intensity
    intensity = lo + (hi - lo) * (0.35 + 0.65 * analysis.scores.energy)

    weights: List[float] = []
    for m in candidates:
        w = 1.0
        if analysis.scores.emotion >= 0.6 and m in ("hold", "slow_zoom", "gentle_zoom", "soft_drift"):
            w += 2.0
        if analysis.scores.energy >= 0.65 and m in ("punch_zoom", "dynamic_zoom", "zoom_in", "film_push"):
            w += 2.2
        if phase in ("emotional", "ceremony") and m in ("hold", "slow_zoom", "gentle_zoom"):
            w += 1.5
        if phase in ("dance", "celebration", "highlights") and m in (
            "punch_zoom", "dynamic_zoom", "zoom_in", "pan_left", "pan_right",
        ):
            w += 1.6
        if analysis.visual.motion < 0.25 and m == "hold":
            w += 0.8  # still footage can take subtle motion — don't over-weight hold
        if analysis.visual.stability < 0.4 and m in ("punch_zoom", "dynamic_zoom"):
            w *= 0.35
        weights.append(w)

    motion = weighted_choice(candidates, weights, rng)
    reasons = [
        f"phase:{phase}",
        f"energy:{analysis.scores.energy:.2f}",
        f"emotion:{analysis.scores.emotion:.2f}",
        f"profile:{profile.id}",
    ]
    return CameraMotionDecision(motion=motion, intensity=round(intensity, 3), reasons=reasons)


def decide_effects(
    analysis: ClipAnalysis,
    profile: StyleProfile,
    history: EditHistory,
    *,
    phase: str,
    rng: random.Random,
) -> EffectDecision:
    palette = list(profile.effect_palette) or ["none"]
    candidates = filter_effects(palette, history, profile.effect_caps)

    # Default bias toward none for refined looks
    weights: List[float] = []
    for fx in candidates:
        w = 1.0
        if fx in ("", "none"):
            w = 2.8 if profile.id in ("romantic", "luxury_wedding", "emotional", "documentary") else 1.6
        if fx == "flash_white" and (analysis.music.near_drop or analysis.scores.energy > 0.75):
            w += 1.8
        if fx == "shake" and analysis.scores.energy > 0.7 and phase in ("dance", "celebration"):
            w += 1.4
        if fx in ("blur_ramp", "zoom_blur") and analysis.music.phrase_boundary:
            w += 1.2
        if fx in ("soft_glow", "light_leak") and analysis.story.romantic > 0.5:
            w += 1.3
        if phase == "emotional" and fx not in ("none", "blur_ramp", ""):
            w *= 0.4
        weights.append(w)

    chosen = weighted_choice(candidates, weights, rng)
    effects = [] if chosen in ("", "none") else [chosen]
    reasons = [f"phase:{phase}", f"section:{analysis.music.section}", f"profile:{profile.id}"]
    if not effects:
        reasons.append("prefer_clean")
    return EffectDecision(effects=effects, reasons=reasons)


def decide_duration(
    analysis: ClipAnalysis,
    profile: StyleProfile,
    history: EditHistory,
    *,
    phase: str,
    remaining: float,
    rng: random.Random,
) -> Tuple[float, List[str]]:
    base = profile.preferred_dur
    if phase in ("emotional", "ceremony", "ending"):
        base *= 1.25
    if phase in ("dance", "highlights", "celebration"):
        base *= 0.85
    if analysis.music.near_drop:
        base *= 0.75
    if analysis.scores.emotion >= 0.7:
        base *= 1.15

    # Anti-repetition: break duration band streaks
    band_streak = history.consecutive_duration_band_streak()
    if band_streak >= 3:
        last = history.records[-1].duration_band if history.records else "medium"
        if last == "short":
            base = max(base, profile.preferred_dur * 1.2)
        elif last == "long":
            base = min(base, profile.preferred_dur * 0.85)

    jitter = 1.0 + rng.uniform(-0.12, 0.12)
    dur = base * jitter
    dur = max(profile.min_dur, min(profile.max_dur, dur))
    dur = min(dur, max(profile.min_dur, remaining))
    # Cap by available source
    dur = min(dur, analysis.duration)

    reasons = [
        f"phase:{phase}",
        f"band:{duration_band(dur)}",
        f"profile_pref:{profile.preferred_dur}",
    ]
    return round(dur, 3), reasons


def decide_grade(profile: StyleProfile) -> ColorGradeDecision:
    if profile.grade_strength <= 0.05:
        return ColorGradeDecision(
            look="none",
            strength=0.0,
            scope="none",
            reasons=["grade_disabled"],
        )
    return ColorGradeDecision(
        look=profile.grade_look,
        strength=profile.grade_strength,
        scope="timeline_micro" if not profile.allow_per_clip_grade else "per_clip",
        reasons=[f"profile:{profile.id}", "unified_timeline_look"],
    )
