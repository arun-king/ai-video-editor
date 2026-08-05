"""Immutable history records for committed edit decisions.

These are memory entries only — History Manager never chooses the next edit.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class HistoryRecord(BaseModel):
    """One committed clip decision stored in History Manager."""

    model_config = ConfigDict(extra="forbid")

    clip_id: str = Field(default="", description="Clip instance id when known.")
    timeline_start: float = Field(
        default=0.0,
        ge=0.0,
        description="Clip start on the output timeline (seconds).",
    )
    timeline_end: float = Field(
        default=0.0,
        ge=0.0,
        description="Clip end on the output timeline (seconds).",
    )
    transition: str = Field(..., min_length=1)
    motion: str = Field(..., min_length=1)
    effects: List[str] = Field(default_factory=list)
    color_grade: str = Field(default="none", description="Grade look token.")
    duration: float = Field(..., gt=0.0)
    speed: float = Field(default=1.0, gt=0.0)
    story_section: str = Field(default="")
    music_section: str = Field(default="")

    @field_validator("effects")
    @classmethod
    def _normalize_effects(cls, value: List[str]) -> List[str]:
        cleaned: List[str] = []
        for raw in value or []:
            token = str(raw or "").strip().lower()
            if token and token not in ("none",) and token not in cleaned:
                cleaned.append(token)
        return cleaned

    @property
    def duration_band(self) -> str:
        from app.services.decision_engine.shared.bands import duration_band

        return duration_band(self.duration)

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump(mode="json")

    @classmethod
    def from_candidate(
        cls,
        candidate: Any,
        *,
        timeline_start: float = 0.0,
        story_section: str = "",
        music_section: str = "",
    ) -> "HistoryRecord":
        """Build a record from an ``EditCandidate``-like object after commit."""
        grade = getattr(candidate, "color_grade", None)
        look = "none"
        if grade is not None:
            look = str(getattr(grade, "look", grade) or "none")
        transition = getattr(candidate, "transition", None)
        motion = getattr(candidate, "motion", None)
        duration = float(getattr(candidate, "duration", 0.0) or 0.0)
        return cls(
            clip_id=str(getattr(candidate, "clip_id", "") or ""),
            timeline_start=float(timeline_start),
            timeline_end=float(timeline_start) + duration,
            transition=str(getattr(transition, "name", transition) or "hard_cut"),
            motion=str(getattr(motion, "motion", motion) or "hold"),
            effects=list(getattr(candidate, "effect_stack", None) or getattr(candidate, "effects", None) or []),
            color_grade=look,
            duration=duration,
            speed=float(getattr(candidate, "speed", 1.0) or 1.0),
            story_section=story_section,
            music_section=music_section,
        )
