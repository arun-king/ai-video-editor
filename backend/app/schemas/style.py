"""Style preset API schemas."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ColorGradeOut(BaseModel):
    contrast: float
    brightness: float
    saturation: float
    gamma: float
    rs: float
    gs: float
    bs: float
    vignette: bool
    vignette_angle: float
    warm_tint: bool
    soft_glow: bool = False
    film_grain: float = 0.0


class StylePresetOut(BaseModel):
    id: str
    name: str
    description: str
    min_clip_duration: float
    max_clip_duration: float
    preferred_clip_duration: float
    transition_type: str
    crossfade_duration: float
    fade_in: float
    fade_out: float
    color_grade: ColorGradeOut
    motion_effect: str
    music_sync_mode: str
    music_volume: float
    beat_snap_strength: float
    aspect_ratio: str
    default_fps: int
    tags: List[str] = []
    weights: Dict[str, float] = Field(default_factory=dict)


class StyleListResponse(BaseModel):
    styles: List[StylePresetOut]
    count: int
