"""Per-clip motion / transition variety for professional-feeling edits.

Instead of applying one global zoom to every clip, each shot gets a look
chosen from a style palette based on story phase, beat strength, and index.
Adjacent clips never share the same motion, and strong beats prefer hard cuts.
"""

from __future__ import annotations

from typing import List, Optional, Sequence, Tuple


# Motions the FFmpeg filter layer understands
HOLD = "hold"
ZOOM_IN = "zoom_in"
ZOOM_OUT = "zoom_out"
PAN_LEFT = "pan_left"
PAN_RIGHT = "pan_right"
PAN_UP = "pan_up"
SOFT_DRIFT = "soft_drift"
FILM_PUSH = "film_push"
GENTLE_ZOOM = "gentle_zoom"
DYNAMIC_ZOOM = "dynamic_zoom"
SLOW_ZOOM = "slow_zoom"
PUNCH_ZOOM = "punch_zoom"

# Soft xfade names (FFmpeg xfade)
_SOFT_XFADES = ("dissolve", "fade", "smoothleft", "smoothright", "circlecrop", "fadewhite")
_DRAMATIC_XFADES = ("fadeblack", "fade", "wipeleft", "wiperight", "distance", "radial")
_CLEAN_XFADES = ("fade", "dissolve", "wipeleft")

# Playback speeds — prefer realtime so edits stay locked to the song
_SPEED_PALETTE = [1.0, 1.0, 0.88, 1.0, 1.0, 0.92, 1.0, 1.05]


# Style → ordered motion palette (rotated) — variety comes from animation, not grade
_MOTION_PALETTES: dict[str, List[str]] = {
    "romantic": [
        SOFT_DRIFT, PAN_LEFT, GENTLE_ZOOM, SLOW_ZOOM, PAN_RIGHT, ZOOM_IN, SOFT_DRIFT, PAN_UP, GENTLE_ZOOM,
    ],
    "cinematic": [
        FILM_PUSH, PAN_LEFT, ZOOM_IN, ZOOM_OUT, DYNAMIC_ZOOM, PAN_RIGHT, SLOW_ZOOM, FILM_PUSH, PAN_UP, GENTLE_ZOOM,
    ],
    "luxury_wedding": [
        SLOW_ZOOM, PAN_RIGHT, GENTLE_ZOOM, SOFT_DRIFT, PAN_LEFT, ZOOM_IN, SLOW_ZOOM, PAN_UP, GENTLE_ZOOM,
    ],
    "traditional": [
        ZOOM_IN, PAN_LEFT, ZOOM_OUT, PAN_RIGHT, SLOW_ZOOM, ZOOM_IN, PAN_UP, FILM_PUSH,
    ],
    "instagram_reel": [
        DYNAMIC_ZOOM, ZOOM_IN, PAN_LEFT, FILM_PUSH, ZOOM_OUT, PAN_RIGHT, PUNCH_ZOOM, DYNAMIC_ZOOM, PAN_UP,
    ],
}

# Style → transition candidates (incoming clip transition into previous)
_TRANSITION_PALETTES: dict[str, List[str]] = {
    "romantic": ["dissolve", "fade", "smoothleft", "smoothright", "fadewhite", "circlecrop", "dissolve"],
    "cinematic": ["fadeblack", "cut", "wipeleft", "distance", "cut", "radial", "wiperight", "fade"],
    "luxury_wedding": ["dissolve", "fade", "smoothleft", "dissolve", "fadewhite", "fade"],
    "traditional": ["cut", "cut", "fade", "cut", "dissolve", "cut"],
    "instagram_reel": ["cut", "cut", "fade", "wipeleft", "cut", "distance", "cut", "fade"],
}

_DEFAULT_CROSSFADE = {
    "romantic": 0.95,
    "cinematic": 0.32,
    "luxury_wedding": 0.75,
    "traditional": 0.20,
    "instagram_reel": 0.08,
}


def _phase_bias(phase: str, style_id: str) -> List[str]:
    """Prefer certain motions in intro / climax / outro."""
    phase = (phase or "rising").lower()
    if style_id == "romantic":
        if phase in ("intro", "outro"):
            return [HOLD, SOFT_DRIFT, GENTLE_ZOOM]
        if phase == "climax":
            return [ZOOM_IN, SOFT_DRIFT, PAN_LEFT, GENTLE_ZOOM]
        return [SOFT_DRIFT, HOLD, PAN_RIGHT, GENTLE_ZOOM]
    if style_id == "cinematic":
        if phase == "intro":
            return [SLOW_ZOOM, PAN_LEFT, FILM_PUSH]
        if phase == "climax":
            return [FILM_PUSH, DYNAMIC_ZOOM, ZOOM_IN, PAN_RIGHT]
        if phase == "outro":
            return [ZOOM_OUT, SLOW_ZOOM, PAN_RIGHT]
        return [FILM_PUSH, PAN_LEFT, SLOW_ZOOM, ZOOM_OUT]
    if phase == "climax":
        return [DYNAMIC_ZOOM, ZOOM_IN, FILM_PUSH]
    if phase in ("intro", "outro"):
        return [SLOW_ZOOM, GENTLE_ZOOM, SOFT_DRIFT]
    return []


def pick_motion(
    *,
    style_id: str,
    index: int,
    story_phase: str = "rising",
    beat_strength: float = 1.0,
    previous: Optional[str] = None,
    scene_type: str = "general",
    labels: Sequence[str] | None = None,
) -> str:
    """Pick a motion for one clip; never repeats the previous motion."""
    key = (style_id or "luxury_wedding").strip().lower()
    palette = list(_MOTION_PALETTES.get(key, _MOTION_PALETTES["luxury_wedding"]))
    # Replace holds in palette with slow zooms so rendered clips always move
    palette = [SLOW_ZOOM if m == HOLD else m for m in palette]
    bias = _phase_bias(story_phase, key)
    bias = [SLOW_ZOOM if m == HOLD else m for m in bias]

    blob = " ".join([scene_type or "", *([str(x).lower() for x in (labels or [])])])
    if any(k in blob for k in ("face", "smile", "couple", "portrait")):
        bias = [SOFT_DRIFT, GENTLE_ZOOM, SLOW_ZOOM] + bias
    if any(k in blob for k in ("danc", "party", "motion", "action")):
        bias = [DYNAMIC_ZOOM, FILM_PUSH, ZOOM_IN, PAN_LEFT] + bias

    # Strong beats → prefer punchier moves (still avoid adjacent dup)
    if beat_strength >= 1.2 and key in ("cinematic", "instagram_reel", "traditional"):
        bias = [FILM_PUSH, DYNAMIC_ZOOM, ZOOM_IN] + bias

    # Soft beats → gentle movement (never frozen hold)
    if beat_strength < 0.9:
        if key == "romantic":
            bias = [SOFT_DRIFT, SLOW_ZOOM, GENTLE_ZOOM] + bias
        else:
            bias = [SLOW_ZOOM, GENTLE_ZOOM] + bias

    candidates = bias + palette
    start = index % max(1, len(palette))
    ordered = candidates[start:] + candidates[:start] + palette

    for m in ordered:
        if m != previous and m != HOLD:
            return m
    return SLOW_ZOOM


def pick_playback_speed(
    *,
    style_id: str,
    index: int,
    story_phase: str = "rising",
    beat_strength: float = 1.0,
    previous: Optional[float] = None,
) -> float:
    """
    Prefer realtime (1.0) so cuts stay locked to the song.
    Only rare gentle slow-mo on soft beats / romantic styles.
    """
    key = (style_id or "luxury_wedding").strip().lower()
    phase = (story_phase or "rising").lower()

    if key == "instagram_reel":
        pool = [1.0, 0.9, 1.0, 1.08, 1.0, 0.88]
    elif phase == "climax" or beat_strength >= 1.2:
        pool = [1.0, 1.0, 1.05, 1.0]
    elif key in ("romantic", "luxury_wedding") and index % 4 == 3:
        pool = [0.88, 1.0]
    else:
        pool = [1.0, 1.0, 0.92, 1.0]

    start = index % len(pool)
    ordered = pool[start:] + pool[:start] + _SPEED_PALETTE
    for s in ordered:
        if previous is None or abs(s - previous) > 0.04 or s == 1.0:
            return round(float(s), 3)
    return 1.0


def pick_transition(
    *,
    style_id: str,
    index: int,
    story_phase: str = "rising",
    beat_strength: float = 1.0,
    previous: Optional[str] = None,
) -> Tuple[str, float]:
    """
    Return (transition_name, crossfade_seconds) for the join INTO this clip.
    Index 0 has no incoming join — callers may ignore.
    """
    key = (style_id or "luxury_wedding").strip().lower()
    palette = _TRANSITION_PALETTES.get(key, _TRANSITION_PALETTES["luxury_wedding"])
    base_cf = _DEFAULT_CROSSFADE.get(key, 0.5)

    # Strong beat → hard cut for energy / music sync
    if beat_strength >= 1.2 and key in ("cinematic", "instagram_reel", "traditional", "luxury_wedding"):
        return "cut", 0.0
    if beat_strength >= 1.35:
        return "cut", 0.0

    # Phase-aware: outro softens, climax hardens
    if story_phase == "outro" and key in ("romantic", "luxury_wedding"):
        return "dissolve", max(base_cf, 1.0)
    if story_phase == "climax" and key == "cinematic":
        choice = palette[index % len(palette)]
        if choice == "cut":
            return "cut", 0.0
        return choice, min(base_cf, 0.28)

    choice = palette[index % len(palette)]
    if previous and choice == previous and len(palette) > 1:
        choice = palette[(index + 1) % len(palette)]

    if choice == "cut":
        return "cut", 0.0

    # Slight duration jitter so every dissolve isn't identical
    jitter = 0.85 + ((index * 17) % 7) * 0.04  # 0.85–1.09
    duration = round(base_cf * jitter, 3)
    if choice in ("fadeblack", "distance", "radial"):
        duration = min(duration, 0.45)
    if choice in ("dissolve", "smoothleft", "smoothright", "circlecrop", "fadewhite"):
        duration = max(duration, 0.55 if key == "romantic" else 0.35)
    return choice, duration


def assign_edit_variety(
    *,
    style_id: str,
    count: int,
    story_phases: Optional[Sequence[str]] = None,
    beat_strengths: Optional[Sequence[float]] = None,
    scene_types: Optional[Sequence[str]] = None,
) -> List[dict]:
    """
    Precompute look metadata for N clips.
    Each item: {motion, transition, transitionDuration, visualEffects, playbackSpeed}
    """
    from app.services.styles.effects import pick_visual_effects

    out: List[dict] = []
    prev_m: Optional[str] = None
    prev_t: Optional[str] = None
    prev_fx: Optional[tuple] = None
    prev_speed: Optional[float] = None
    for i in range(count):
        phase = (story_phases[i] if story_phases and i < len(story_phases) else "rising") or "rising"
        strength = float(beat_strengths[i]) if beat_strengths and i < len(beat_strengths) else 1.0
        stype = (scene_types[i] if scene_types and i < len(scene_types) else "general") or "general"
        motion = pick_motion(
            style_id=style_id,
            index=i,
            story_phase=phase,
            beat_strength=strength,
            previous=prev_m,
            scene_type=stype,
        )
        speed = pick_playback_speed(
            style_id=style_id,
            index=i,
            story_phase=phase,
            beat_strength=strength,
            previous=prev_speed,
        )
        fx = pick_visual_effects(
            style_id=style_id,
            index=i,
            story_phase=phase,
            beat_strength=strength,
            scene_type=stype,
            previous=prev_fx,
        )
        if i == 0:
            transition, td = "cut", 0.0
        else:
            transition, td = pick_transition(
                style_id=style_id,
                index=i,
                story_phase=phase,
                beat_strength=strength,
                previous=prev_t,
            )
        out.append({
            "motion": motion,
            "transition": transition,
            "transitionDuration": td,
            "storyPhase": phase,
            "visualEffects": fx,
            "playbackSpeed": speed,
        })
        prev_m = motion
        prev_t = transition
        prev_fx = tuple(fx)
        prev_speed = speed
    return out
