"""
Editing style presets — control pacing, transitions, grading, motion, and music sync.

Styles:
  - luxury_wedding
  - romantic
  - traditional
  - cinematic
  - instagram_reel
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Literal, Optional

from app.services.timeline.models import TimelineConfig

StyleId = Literal[
    "luxury_wedding",
    "romantic",
    "traditional",
    "cinematic",
    "instagram_reel",
]

TransitionType = Literal["cut", "crossfade", "dissolve", "fade_black"]
MotionEffect = Literal[
    "none",
    "slow_zoom",
    "gentle_zoom",
    "dynamic_zoom",
    "soft_drift",
    "film_push",
    "punch_zoom",
    "zoom_in",
    "zoom_out",
    "pan_left",
    "pan_right",
    "pan_up",
    "hold",
]
MusicSyncMode = Literal["loose", "balanced", "strict"]


@dataclass(frozen=True)
class ColorGrade:
    """FFmpeg-oriented color grade parameters."""

    contrast: float = 1.0
    brightness: float = 0.0
    saturation: float = 1.0
    gamma: float = 1.0
    # colorbalance shadows/mids/highlights red/green/blue shifts (-1..1)
    rs: float = 0.0
    gs: float = 0.0
    bs: float = 0.0
    vignette: bool = False
    vignette_angle: float = 0.628  # ~PI/5
    warm_tint: bool = False
    # Look extras (style differentiation)
    soft_glow: bool = False
    film_grain: float = 0.0  # 0–30 typical


@dataclass(frozen=True)
class StylePreset:
    """Full editing style controlling timeline + render look."""

    id: str
    name: str
    description: str

    # Clip duration
    min_clip_duration: float
    max_clip_duration: float
    preferred_clip_duration: float

    # Transitions
    transition_type: TransitionType
    crossfade_duration: float
    fade_in: float
    fade_out: float

    # Color grading
    color_grade: ColorGrade

    # Motion
    motion_effect: MotionEffect

    # Music synchronization
    music_sync_mode: MusicSyncMode
    music_volume: float
    beat_snap_strength: float  # 0–1 how tightly intervals hug preferred duration
    weight_highlight: float
    weight_emotion: float
    weight_motion: float
    weight_freshness: float
    weight_story_fit: float
    climax_motion_bonus: float
    intro_face_bonus: float

    # Output preferences
    aspect_ratio: str = "16:9"  # 16:9 | 9:16
    default_fps: int = 30
    recent_history_size: int = 3
    max_duration_jump_ratio: float = 2.0

    tags: List[str] = field(default_factory=list)

    def to_timeline_config(self) -> TimelineConfig:
        """Map style pacing + scoring into TimelineConfig."""
        # Strict sync → tighter preferred window / smaller jumps
        jump = self.max_duration_jump_ratio
        if self.music_sync_mode == "strict":
            jump = min(jump, 1.6)
        elif self.music_sync_mode == "loose":
            jump = max(jump, 2.5)

        return TimelineConfig(
            min_clip_duration=self.min_clip_duration,
            max_clip_duration=self.max_clip_duration,
            preferred_clip_duration=self.preferred_clip_duration,
            recent_history_size=self.recent_history_size,
            forbid_adjacent_duplicate=True,
            max_duration_jump_ratio=jump,
            weight_highlight=self.weight_highlight,
            weight_emotion=self.weight_emotion,
            weight_motion=self.weight_motion,
            weight_freshness=self.weight_freshness,
            weight_story_fit=self.weight_story_fit,
            climax_motion_bonus=self.climax_motion_bonus,
            intro_face_bonus=self.intro_face_bonus,
        )

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        return data

    def render_overrides(self) -> Dict[str, Any]:
        """Defaults applied when starting a render with this style."""
        return {
            "style_id": self.id,
            "crossfade_duration": self.crossfade_duration if self.transition_type != "cut" else 0.0,
            "transition_type": self.transition_type,
            "fade_in": self.fade_in,
            "fade_out": self.fade_out,
            "music_volume": self.music_volume,
            "motion_effect": self.motion_effect,
            "color_grade": asdict(self.color_grade),
            "aspect_ratio": self.aspect_ratio,
            "fps": self.default_fps,
            "music_sync_mode": self.music_sync_mode,
        }


# ── Preset catalog ────────────────────────────────────────────

LUXURY_WEDDING = StylePreset(
    id="luxury_wedding",
    name="Luxury Wedding",
    description="Elegant, slow-paced storytelling with warm gold tones and soft dissolves.",
    min_clip_duration=2.5,
    max_clip_duration=5.0,
    preferred_clip_duration=3.5,
    transition_type="dissolve",
    crossfade_duration=0.8,
    fade_in=1.5,
    fade_out=2.0,
    color_grade=ColorGrade(
        contrast=1.05, brightness=0.02, saturation=1.08, gamma=1.02,
        rs=0.07, gs=0.02, bs=-0.04, vignette=True, warm_tint=True,
    ),
    motion_effect="slow_zoom",
    music_sync_mode="balanced",
    music_volume=0.80,
    beat_snap_strength=0.6,
    weight_highlight=0.30,
    weight_emotion=0.25,
    weight_motion=0.10,
    weight_freshness=0.20,
    weight_story_fit=0.15,
    climax_motion_bonus=0.10,
    intro_face_bonus=0.15,
    aspect_ratio="16:9",
    default_fps=30,
    recent_history_size=4,
    max_duration_jump_ratio=1.8,
    tags=["elegant", "warm", "slow"],
)

ROMANTIC = StylePreset(
    id="romantic",
    name="Romantic",
    description="Soft, longer shots with blush warmth, soft glow, and dreamy dissolves.",
    min_clip_duration=2.8,
    max_clip_duration=5.5,
    preferred_clip_duration=4.0,
    transition_type="dissolve",
    crossfade_duration=1.1,
    fade_in=1.6,
    fade_out=2.2,
    color_grade=ColorGrade(
        contrast=0.92, brightness=0.05, saturation=1.12, gamma=1.08,
        rs=0.12, gs=0.02, bs=0.04, vignette=False, warm_tint=True,
        soft_glow=True, film_grain=0.0,
    ),
    motion_effect="soft_drift",
    music_sync_mode="loose",
    music_volume=0.82,
    beat_snap_strength=0.35,
    weight_highlight=0.22,
    weight_emotion=0.40,
    weight_motion=0.08,
    weight_freshness=0.15,
    weight_story_fit=0.15,
    climax_motion_bonus=0.06,
    intro_face_bonus=0.20,
    aspect_ratio="16:9",
    default_fps=30,
    recent_history_size=3,
    max_duration_jump_ratio=2.6,
    tags=["soft", "emotional", "warm", "glow"],
)

TRADITIONAL = StylePreset(
    id="traditional",
    name="Traditional",
    description="Classic ceremony pacing with natural color and clean cuts.",
    min_clip_duration=2.0,
    max_clip_duration=4.0,
    preferred_clip_duration=2.8,
    transition_type="cut",
    crossfade_duration=0.25,
    fade_in=0.8,
    fade_out=1.2,
    color_grade=ColorGrade(
        contrast=1.0, brightness=0.0, saturation=1.05, gamma=1.0,
        rs=0.03, gs=0.02, bs=-0.02, vignette=False, warm_tint=True,
    ),
    motion_effect="none",
    music_sync_mode="balanced",
    music_volume=0.88,
    beat_snap_strength=0.55,
    weight_highlight=0.35,
    weight_emotion=0.20,
    weight_motion=0.15,
    weight_freshness=0.20,
    weight_story_fit=0.10,
    climax_motion_bonus=0.12,
    intro_face_bonus=0.12,
    aspect_ratio="16:9",
    default_fps=30,
    recent_history_size=3,
    max_duration_jump_ratio=2.0,
    tags=["classic", "natural", "ceremony"],
)

CINEMATIC = StylePreset(
    id="cinematic",
    name="Cinematic",
    description="Film look: teal-orange grade, grain, punch-ins, and fade-to-black cuts.",
    min_clip_duration=1.4,
    max_clip_duration=3.0,
    preferred_clip_duration=2.0,
    transition_type="fade_black",
    crossfade_duration=0.35,
    fade_in=0.6,
    fade_out=1.0,
    color_grade=ColorGrade(
        contrast=1.22, brightness=-0.04, saturation=0.90, gamma=0.92,
        rs=0.12, gs=-0.02, bs=-0.10, vignette=True, vignette_angle=0.72,
        warm_tint=False, soft_glow=False, film_grain=14.0,
    ),
    motion_effect="film_push",
    music_sync_mode="strict",
    music_volume=0.92,
    beat_snap_strength=0.90,
    weight_highlight=0.32,
    weight_emotion=0.12,
    weight_motion=0.28,
    weight_freshness=0.13,
    weight_story_fit=0.15,
    climax_motion_bonus=0.25,
    intro_face_bonus=0.06,
    aspect_ratio="16:9",
    default_fps=24,
    recent_history_size=5,
    max_duration_jump_ratio=1.5,
    tags=["film", "dramatic", "teal-orange", "grain"],
)

INSTAGRAM_REEL = StylePreset(
    id="instagram_reel",
    name="Instagram Reel",
    description="Vertical, snappy cuts locked tightly to the beat for social share.",
    min_clip_duration=0.8,
    max_clip_duration=2.2,
    preferred_clip_duration=1.4,
    transition_type="cut",
    crossfade_duration=0.0,
    fade_in=0.2,
    fade_out=0.4,
    color_grade=ColorGrade(
        contrast=1.12, brightness=0.03, saturation=1.25, gamma=1.0,
        rs=0.04, gs=0.0, bs=0.0, vignette=False, warm_tint=False,
    ),
    motion_effect="dynamic_zoom",
    music_sync_mode="strict",
    music_volume=1.0,
    beat_snap_strength=1.0,
    weight_highlight=0.40,
    weight_emotion=0.15,
    weight_motion=0.25,
    weight_freshness=0.15,
    weight_story_fit=0.05,
    climax_motion_bonus=0.20,
    intro_face_bonus=0.05,
    aspect_ratio="9:16",
    default_fps=30,
    recent_history_size=5,
    max_duration_jump_ratio=1.5,
    tags=["vertical", "social", "fast"],
)

STYLE_PRESETS: Dict[str, StylePreset] = {
    p.id: p
    for p in (LUXURY_WEDDING, ROMANTIC, TRADITIONAL, CINEMATIC, INSTAGRAM_REEL)
}


def list_presets() -> List[StylePreset]:
    return list(STYLE_PRESETS.values())


def get_preset(style_id: str) -> StylePreset:
    from app.services.decision_engine.shared.style_ids import (
        COMMON_STYLE_ALIASES,
        normalize_style_key,
    )

    key = normalize_style_key(style_id)
    # Preset-only aliases (changing get_profile for these would alter creative fallbacks)
    aliases = {
        **COMMON_STYLE_ALIASES,
        "wedding": "luxury_wedding",
        "instagram": "instagram_reel",
        "ig": "instagram_reel",
    }
    key = aliases.get(key, key)
    if key not in STYLE_PRESETS:
        raise KeyError(f"Unknown style preset: {style_id}")
    return STYLE_PRESETS[key]


def resolve_output_size(style: StylePreset, resolution: str) -> tuple[int, int]:
    """
    Map style aspect + requested resolution to width/height.
    Instagram Reel forces 9:16 vertical frame.
    """
    res = resolution.lower().replace(" ", "")
    is_4k = res in ("4k", "2160p", "3840x2160", "uhd")
    if style.aspect_ratio == "9:16":
        return (2160, 3840) if is_4k else (1080, 1920)
    return (3840, 2160) if is_4k else (1920, 1080)
