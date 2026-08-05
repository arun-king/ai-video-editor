"""
Anti-Repetition package.

Reweights candidate scores for variety (cooldowns, decay, diversity,
distribution balancing). Does not select the final edit.
"""

from __future__ import annotations

from app.services.decision_engine.anti_repetition.engine import AntiRepetitionEngine
from app.services.decision_engine.anti_repetition.models import (
    AdjustedCandidate,
    AntiRepetitionConfig,
    ScoreAdjustment,
)

__all__ = [
    "AdjustedCandidate",
    "AntiRepetitionConfig",
    "AntiRepetitionEngine",
    "ScoreAdjustment",
]
