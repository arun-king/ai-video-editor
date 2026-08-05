"""
Cinematic Rules Engine.

Biases Candidate Scoring for emotional moments, eye contact, hugs,
ring exchange, bride entry, and first dance — by adjusting scores only.

Does not hardcode transitions. Does not modify rendering / TimelinePlan.
"""

from __future__ import annotations

from app.services.cinematic_rules.engine import (
    CinematicRulesEngine,
    detect_moments,
    score_candidate_adjustment,
)
from app.services.cinematic_rules.models import (
    CinematicMoment,
    CinematicRule,
    MomentMatch,
    RuleScoreDelta,
)
from app.services.cinematic_rules.rules import CINEMATIC_RULES, get_rule

__all__ = [
    "CINEMATIC_RULES",
    "CinematicMoment",
    "CinematicRule",
    "CinematicRulesEngine",
    "MomentMatch",
    "RuleScoreDelta",
    "detect_moments",
    "get_rule",
    "score_candidate_adjustment",
]
