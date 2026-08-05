"""Style profiles — priors, legal sets, and rarity caps (not stamped templates)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from app.services.decision_engine.shared.style_ids import (
    COMMON_STYLE_ALIASES,
    normalize_style_key,
)


@dataclass(frozen=True)
class StyleProfile:
    id: str
    label: str
    # Transition
    transition_categories: Tuple[str, ...]
    soft_crossfade: float
    # Motion
    motion_palette: Tuple[str, ...]
    motion_intensity: Tuple[float, float]  # min, max
    # Effects (animation / cinematic accents — optional color looks separate)
    effect_palette: Tuple[str, ...]
    effect_caps: Dict[str, float]  # max fraction of clips
    # Grade
    grade_look: str
    grade_strength: float
    allow_per_clip_grade: bool
    # Pacing
    min_dur: float
    max_dur: float
    preferred_dur: float
    # Music sync
    sync_mode: str  # loose | balanced | strict
    hard_cut_beat_threshold: float
    # Story arc weights (phase → relative length share)
    arc_shares: Dict[str, float] = field(default_factory=dict)


# Canonical wedding arcs
_DEFAULT_ARC = {
    "opening": 0.08,
    "intro": 0.10,
    "prep": 0.10,
    "ceremony": 0.18,
    "celebration": 0.12,
    "emotional": 0.12,
    "dance": 0.14,
    "highlights": 0.10,
    "ending": 0.06,
}

PROFILES: Dict[str, StyleProfile] = {
    "romantic": StyleProfile(
        id="romantic",
        label="Wedding Romantic",
        transition_categories=("soft", "luxury"),
        soft_crossfade=0.85,
        motion_palette=("hold", "soft_drift", "gentle_zoom", "slow_zoom", "pan_left", "pan_right"),
        motion_intensity=(0.85, 1.15),
        effect_palette=("none", "blur_ramp", "soft_glow", "light_leak"),
        effect_caps={"flash_white": 0.05, "shake": 0.05, "slow_mo": 0.15},
        grade_look="warm",
        grade_strength=0.55,
        allow_per_clip_grade=False,
        min_dur=2.2,
        max_dur=4.5,
        preferred_dur=3.2,
        sync_mode="balanced",
        hard_cut_beat_threshold=1.55,
        arc_shares={**_DEFAULT_ARC, "emotional": 0.18, "dance": 0.08},
    ),
    "luxury_wedding": StyleProfile(
        id="luxury_wedding",
        label="Wedding Luxury",
        transition_categories=("luxury", "soft", "cinematic"),
        soft_crossfade=0.75,
        motion_palette=("hold", "slow_zoom", "gentle_zoom", "film_push", "soft_drift", "pan_up"),
        motion_intensity=(0.9, 1.2),
        effect_palette=("none", "light_leak", "blur_ramp", "vignette_soft", "soft_glow"),
        effect_caps={"flash_white": 0.04, "shake": 0.03, "slow_mo": 0.28},
        grade_look="golden",
        grade_strength=0.6,
        allow_per_clip_grade=False,
        min_dur=2.5,
        max_dur=5.0,
        preferred_dur=3.6,
        sync_mode="balanced",
        hard_cut_beat_threshold=1.6,
        arc_shares={**_DEFAULT_ARC, "prep": 0.14, "ceremony": 0.2},
    ),
    "cinematic": StyleProfile(
        id="cinematic",
        label="Wedding Cinematic",
        transition_categories=("cinematic", "dynamic", "soft"),
        soft_crossfade=0.35,
        motion_palette=(
            "film_push", "pan_left", "pan_right", "zoom_in", "zoom_out",
            "dynamic_zoom", "slow_zoom", "gentle_zoom", "pan_up",
        ),
        motion_intensity=(1.0, 1.45),
        effect_palette=("none", "blur_ramp", "zoom_blur", "shake", "flash_white"),
        effect_caps={"flash_white": 0.12, "shake": 0.12, "slow_mo": 0.12},
        grade_look="cinematic",
        grade_strength=0.35,
        allow_per_clip_grade=False,
        min_dur=1.4,
        max_dur=3.2,
        preferred_dur=2.1,
        sync_mode="strict",
        hard_cut_beat_threshold=1.2,
        arc_shares=dict(_DEFAULT_ARC),
    ),
    "traditional": StyleProfile(
        id="traditional",
        label="Wedding Traditional",
        transition_categories=("documentary", "soft", "dynamic"),
        soft_crossfade=0.25,
        motion_palette=("zoom_in", "zoom_out", "pan_left", "pan_right", "slow_zoom", "hold"),
        motion_intensity=(0.95, 1.3),
        effect_palette=("none", "blur_ramp"),
        effect_caps={"flash_white": 0.06, "shake": 0.05, "slow_mo": 0.08},
        grade_look="warm",
        grade_strength=0.4,
        allow_per_clip_grade=False,
        min_dur=1.8,
        max_dur=3.5,
        preferred_dur=2.4,
        sync_mode="balanced",
        hard_cut_beat_threshold=1.35,
        arc_shares={**_DEFAULT_ARC, "ceremony": 0.22, "dance": 0.1},
    ),
    "instagram_reel": StyleProfile(
        id="instagram_reel",
        label="Wedding Instagram Reel",
        transition_categories=("dynamic", "flash"),
        soft_crossfade=0.08,
        motion_palette=(
            "punch_zoom", "dynamic_zoom", "zoom_in", "zoom_out",
            "film_push", "pan_left", "pan_right",
        ),
        motion_intensity=(1.15, 1.7),
        effect_palette=("none", "shake", "blur_ramp", "zoom_blur", "flash_white"),
        effect_caps={"flash_white": 0.18, "shake": 0.2, "slow_mo": 0.1},
        grade_look="natural",
        grade_strength=0.15,
        allow_per_clip_grade=False,
        min_dur=0.8,
        max_dur=1.9,
        preferred_dur=1.2,
        sync_mode="strict",
        hard_cut_beat_threshold=1.1,
        arc_shares={
            "opening": 0.1,
            "intro": 0.1,
            "ceremony": 0.15,
            "celebration": 0.15,
            "dance": 0.25,
            "highlights": 0.15,
            "ending": 0.1,
        },
    ),
    "emotional": StyleProfile(
        id="emotional",
        label="Wedding Emotional",
        transition_categories=("soft", "luxury"),
        soft_crossfade=1.0,
        motion_palette=("hold", "slow_zoom", "gentle_zoom", "soft_drift"),
        motion_intensity=(0.8, 1.1),
        effect_palette=("none", "blur_ramp"),
        effect_caps={"flash_white": 0.02, "shake": 0.02, "slow_mo": 0.2},
        grade_look="moody",
        grade_strength=0.5,
        allow_per_clip_grade=False,
        min_dur=2.8,
        max_dur=6.0,
        preferred_dur=4.0,
        sync_mode="loose",
        hard_cut_beat_threshold=1.7,
        arc_shares={**_DEFAULT_ARC, "emotional": 0.22, "ceremony": 0.2, "dance": 0.06},
    ),
    "documentary": StyleProfile(
        id="documentary",
        label="Wedding Documentary",
        transition_categories=("documentary", "dynamic"),
        soft_crossfade=0.12,
        motion_palette=("hold", "pan_left", "pan_right", "slow_zoom"),
        motion_intensity=(0.85, 1.15),
        effect_palette=("none",),
        effect_caps={"flash_white": 0.02, "shake": 0.02, "slow_mo": 0.05},
        grade_look="natural",
        grade_strength=0.1,
        allow_per_clip_grade=False,
        min_dur=1.8,
        max_dur=4.0,
        preferred_dur=2.6,
        sync_mode="loose",
        hard_cut_beat_threshold=1.5,
        arc_shares=dict(_DEFAULT_ARC),
    ),
}

# Map existing preset ids → decision profiles
_ALIAS = {
    **COMMON_STYLE_ALIASES,
    "romantic": "romantic",
    "luxury_wedding": "luxury_wedding",
    "cinematic": "cinematic",
    "traditional": "traditional",
    "instagram_reel": "instagram_reel",
    "emotional": "emotional",
    "documentary": "documentary",
}


def get_profile(style_id: str) -> StyleProfile:
    key = normalize_style_key(style_id, default="cinematic")
    key = _ALIAS.get(key, key)
    if key not in PROFILES:
        # wedding_* aliases
        if key.startswith("wedding_"):
            key = key[len("wedding_") :]
            key = _ALIAS.get(key, key)
    return PROFILES.get(key, PROFILES["cinematic"])
