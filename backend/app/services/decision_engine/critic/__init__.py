"""
Editor Critic package.

Reviews a ``TimelinePlan`` for pacing, sync, diversity, density, emotion,
and continuity. Reports quality — never renders.
"""

from __future__ import annotations

from app.services.decision_engine.critic.critic import EditorCritic
from app.services.decision_engine.critic.models import (
    CriticIssue,
    CriticReport,
    CriticSuggestion,
    DimensionScore,
    RegenSegment,
)

__all__ = [
    "CriticIssue",
    "CriticReport",
    "CriticSuggestion",
    "DimensionScore",
    "EditorCritic",
    "RegenSegment",
]
