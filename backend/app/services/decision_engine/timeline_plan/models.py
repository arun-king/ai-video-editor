"""
TimelinePlan — sole render source of truth for the Decision Engine.

This document is the frozen edit intent the renderer must execute.
It is JSON-serializable and suitable for PostgreSQL JSONB storage
(e.g. on ``timelines.clips`` / ``timelines.settings``).

Do not invent creative fields at render time from this model: if a field
is missing, fix the Decision Engine — do not patch in FFmpeg code.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class BeatAlignment(BaseModel):
    """How this clip slot sits on the music beat grid."""

    model_config = ConfigDict(extra="forbid")

    beat_start: float = Field(
        ...,
        ge=0.0,
        description="Song time (seconds) of the beat that opens this clip slot.",
    )
    beat_end: float = Field(
        ...,
        ge=0.0,
        description="Song time (seconds) of the beat that closes this clip slot.",
    )
    snapped: bool = Field(
        default=True,
        description="True when start/end were snapped to the beat grid.",
    )
    beat_strength: float = Field(
        default=1.0,
        ge=0.0,
        description="Strength of the opening beat used for alignment.",
    )
    offset_sec: float = Field(
        default=0.0,
        description="Signed drift from the ideal beat boundary in seconds.",
    )

    @model_validator(mode="after")
    def _validate_order(self) -> "BeatAlignment":
        if self.beat_end < self.beat_start:
            raise ValueError("beat_end must be >= beat_start")
        return self


class TransitionSpec(BaseModel):
    """Incoming transition into this clip (tokens only — not FFmpeg graphs)."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, description="Transition token, e.g. hard_cut, dissolve.")
    category: str = Field(
        default="dynamic",
        description="Style category, e.g. soft, luxury, cinematic, dynamic, flash, documentary.",
    )
    duration_sec: float = Field(
        default=0.0,
        ge=0.0,
        description="Transition duration in seconds (0 for a hard cut).",
    )


class CameraMotionSpec(BaseModel):
    """Camera motion treatment for this clip (tokens only)."""

    model_config = ConfigDict(extra="forbid")

    motion: str = Field(..., min_length=1, description="Motion token, e.g. slow_zoom, pan_left.")
    intensity: float = Field(
        default=1.0,
        ge=0.0,
        description="Relative motion strength consumed by the renderer.",
    )


class ColorGradeSpec(BaseModel):
    """Color grade look tokens (not FFmpeg filter strings)."""

    model_config = ConfigDict(extra="forbid")

    look: str = Field(
        default="none",
        description="Grade look token, e.g. none, warm, golden, cinematic, natural.",
    )
    strength: float = Field(default=0.0, ge=0.0, le=1.0)
    scope: str = Field(
        default="clip",
        description="clip | timeline | none — where this grade applies.",
    )


class TimelineClipPlan(BaseModel):
    """One clip on the TimelinePlan — complete creative + timing contract."""

    model_config = ConfigDict(extra="forbid")

    clip_id: str = Field(..., min_length=1, description="Stable id for this planned clip instance.")

    # Timeline placement
    start_time: float = Field(..., ge=0.0, description="Clip start on the output timeline (seconds).")
    end_time: float = Field(..., ge=0.0, description="Clip end on the output timeline (seconds).")

    # Narrative / music context at this slot
    story_section: str = Field(
        ...,
        min_length=1,
        description="Story phase id, e.g. opening, ceremony, dance, ending.",
    )
    music_section: str = Field(
        ...,
        min_length=1,
        description="Music section at this slot, e.g. intro, verse, chorus, outro.",
    )

    # Creative decisions (tokens)
    transition: TransitionSpec
    camera_motion: CameraMotionSpec
    effects: List[str] = Field(
        default_factory=list,
        description="Ordered effect tokens, e.g. blur_ramp, flash_white. Empty = clean.",
    )
    color_grade: ColorGradeSpec = Field(default_factory=ColorGradeSpec)
    speed: float = Field(
        default=1.0,
        gt=0.0,
        description="Playback speed (1.0 = realtime).",
    )

    # Sync + quality
    beat_alignment: BeatAlignment
    confidence_score: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Decision confidence for this clip (0–1).",
    )

    # Source media binding — required for TimelinePlan to be renderable alone
    video_id: str = Field(..., min_length=1, description="Source video identifier.")
    source_start: float = Field(..., ge=0.0, description="In-point in the source video (seconds).")
    source_end: float = Field(..., ge=0.0, description="Out-point in the source video (seconds).")

    @field_validator("effects")
    @classmethod
    def _normalize_effects(cls, value: List[str]) -> List[str]:
        cleaned: List[str] = []
        for raw in value or []:
            token = str(raw or "").strip().lower()
            if token and token not in ("none",) and token not in cleaned:
                cleaned.append(token)
        return cleaned

    @model_validator(mode="after")
    def _validate_windows(self) -> "TimelineClipPlan":
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be > start_time")
        if self.source_end <= self.source_start:
            raise ValueError("source_end must be > source_start")
        return self

    @property
    def duration(self) -> float:
        return max(0.0, self.end_time - self.start_time)


class TimelinePlan(BaseModel):
    """
    Complete edit intent — the only source of truth for rendering.

    Persist with ``model_dump(mode="json")`` into PostgreSQL JSONB.
    Reload with ``TimelinePlan.model_validate(data)`` or ``from_json``.
    """

    model_config = ConfigDict(extra="forbid")

    schema_name: str = Field(
        default="timeline_plan.v1",
        alias="schema",
        description="Document schema id for migrations / readers.",
    )
    version: int = Field(default=1, ge=1)
    plan_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Unique id for this plan document.",
    )

    style_id: str = Field(..., min_length=1)
    profile_id: str = Field(..., min_length=1)

    music_start: float = Field(
        default=0.0,
        ge=0.0,
        description="Song time (seconds) aligned to timeline t=0.",
    )
    duration: float = Field(
        default=0.0,
        ge=0.0,
        description="Total planned timeline duration in seconds.",
    )

    # Default grade for the whole plan; clips may override via clip.color_grade
    color_grade: ColorGradeSpec = Field(default_factory=ColorGradeSpec)

    clips: List[TimelineClipPlan] = Field(default_factory=list)

    project_id: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    meta: Dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _sync_duration(self) -> "TimelinePlan":
        if self.clips:
            computed = max(c.end_time for c in self.clips)
            if self.duration <= 0.0:
                self.duration = computed
        return self

    # ── Serialization helpers (JSON / PostgreSQL JSONB) ─────────

    def to_dict(self) -> Dict[str, Any]:
        """JSON-compatible dict (datetimes → ISO strings). Safe for JSONB."""
        return self.model_dump(mode="json", by_alias=True)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TimelinePlan":
        """Build a plan from a dict (e.g. loaded from PostgreSQL JSONB)."""
        return cls.model_validate(data)

    def to_json(self, *, indent: Optional[int] = None) -> str:
        """Serialize to a JSON string."""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    @classmethod
    def from_json(cls, raw: str) -> "TimelinePlan":
        """Parse a plan from a JSON string."""
        return cls.from_dict(json.loads(raw))

    @property
    def clip_count(self) -> int:
        return len(self.clips)
