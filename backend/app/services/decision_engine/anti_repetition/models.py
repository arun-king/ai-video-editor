"""Configuration and result models for the Anti-Repetition Engine.

The engine only adjusts scores — it never commits an edit choice.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.services.decision_engine.candidates.models import EditCandidate, ScoredCandidate


class AntiRepetitionConfig(BaseModel):
    """Tunable cooldowns, decay, bonuses, and balancing strengths."""

    model_config = ConfigDict(extra="forbid")

    # Cooldown lengths in recent clip steps (adjacent = 1)
    transition_cooldown: int = Field(default=2, ge=0)
    motion_cooldown: int = Field(default=2, ge=0)
    effect_cooldown: int = Field(default=3, ge=0)
    pacing_cooldown: int = Field(default=3, ge=0)

    # Probability decay: older repeats cost decay^distance less
    decay_rate: float = Field(default=0.65, gt=0.0, le=1.0)

    # Base penalty magnitudes (subtracted from score)
    transition_penalty: float = Field(default=0.18, ge=0.0)
    motion_penalty: float = Field(default=0.22, ge=0.0)
    effect_penalty: float = Field(default=0.14, ge=0.0)
    pacing_penalty: float = Field(default=0.10, ge=0.0)

    # Over-representation threshold vs uniform share for distribution balancing
    distribution_excess_margin: float = Field(default=0.08, ge=0.0)
    distribution_penalty: float = Field(default=0.12, ge=0.0)
    distribution_underuse_bonus: float = Field(default=0.06, ge=0.0)

    # Diversity: bonus when several dimensions differ from the last commit
    diversity_bonus: float = Field(default=0.08, ge=0.0)
    full_diversity_bonus: float = Field(default=0.12, ge=0.0)

    # Floor / ceiling after adjustment
    min_score: float = Field(default=0.0, ge=0.0)
    max_score: float = Field(default=1.5, ge=0.0)


class ScoreAdjustment(BaseModel):
    """How anti-repetition changed one candidate's score."""

    model_config = ConfigDict(extra="forbid")

    transition_penalty: float = 0.0
    motion_penalty: float = 0.0
    effect_penalty: float = 0.0
    pacing_penalty: float = 0.0
    distribution_penalty: float = 0.0
    diversity_bonus: float = 0.0
    distribution_bonus: float = 0.0
    total_delta: float = 0.0
    reasons: List[str] = Field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump(mode="json")


class AdjustedCandidate(BaseModel):
    """Scored candidate after anti-repetition reweighting (not a final pick)."""

    model_config = ConfigDict(extra="forbid")

    candidate: EditCandidate
    original_score: float = Field(ge=0.0)
    adjusted_score: float = Field(ge=0.0)
    adjustment: ScoreAdjustment
    scored: Optional[ScoredCandidate] = None

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump(mode="json")
