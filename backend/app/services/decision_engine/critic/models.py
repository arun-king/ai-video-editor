"""Editor Critic report models — quality review of a TimelinePlan.

The Critic evaluates plans only. It never renders video or invents edits.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class DimensionScore(BaseModel):
    """One evaluation axis with a 0–1 score and short note."""

    model_config = ConfigDict(extra="forbid")

    name: str
    score: float = Field(ge=0.0, le=1.0)
    note: str = ""


class CriticIssue(BaseModel):
    """A detected problem on the timeline or a specific clip."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(..., description="Machine-stable issue code.")
    severity: str = Field(
        default="warning",
        description="info | warning | error",
    )
    message: str
    clip_id: Optional[str] = None
    dimension: Optional[str] = None


class CriticSuggestion(BaseModel):
    """Actionable guidance to improve the plan (not an auto-edit)."""

    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    clip_id: Optional[str] = None
    dimension: Optional[str] = None


class RegenSegment(BaseModel):
    """Contiguous timeline segment that should be regenerated (not the whole plan)."""

    model_config = ConfigDict(extra="forbid")

    start_index: int = Field(..., ge=0)
    end_index: int = Field(..., ge=0, description="Inclusive clip index.")
    clip_ids: List[str] = Field(default_factory=list)
    reasons: List[str] = Field(default_factory=list)


class CriticReport(BaseModel):
    """Full Editor Critic output for one TimelinePlan."""

    model_config = ConfigDict(extra="forbid")

    quality_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Overall plan quality (0–1).",
    )
    dimensions: List[DimensionScore] = Field(default_factory=list)
    issues: List[CriticIssue] = Field(default_factory=list)
    suggestions: List[CriticSuggestion] = Field(default_factory=list)
    clips_requiring_regeneration: List[str] = Field(
        default_factory=list,
        description="Clip ids the Orchestrator should regenerate (segment-scoped).",
    )
    regen_segments: List[RegenSegment] = Field(
        default_factory=list,
        description="Affected timeline segments only — never implies a full replan.",
    )
    plan_id: Optional[str] = None
    clip_count: int = 0
    meta: Dict[str, Any] = Field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump(mode="json")
