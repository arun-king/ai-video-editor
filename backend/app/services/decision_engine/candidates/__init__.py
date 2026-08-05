"""
Candidate search package.

Candidate Generator emits legal options; Candidate Scorer ranks them.
Anti-Repetition and selectors consume those results — this package does
not commit the final creative choice by itself.
"""

from __future__ import annotations

from app.services.decision_engine.candidates.generator import (
    DEFAULT_CANDIDATES,
    MAX_CANDIDATES,
    MIN_CANDIDATES,
    CandidateGenerator,
)
from app.services.decision_engine.candidates.models import (
    EditCandidate,
    ScoreBreakdown,
    ScoredCandidate,
)
from app.services.decision_engine.candidates.scorer import CandidateScorer

__all__ = [
    "CandidateGenerator",
    "CandidateScorer",
    "DEFAULT_CANDIDATES",
    "EditCandidate",
    "MAX_CANDIDATES",
    "MIN_CANDIDATES",
    "ScoreBreakdown",
    "ScoredCandidate",
]
