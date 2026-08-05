"""
Shot Grammar Engine — action/reaction sequencing for Candidate Scoring.

Influences scores only; does not hardcode transitions or modify rendering.
"""

from __future__ import annotations

from app.services.shot_grammar.engine import ShotGrammarEngine, pair_score_adjustment
from app.services.shot_grammar.models import PairScoreDelta, ShotPairRule
from app.services.shot_grammar.rules import PAIR_RULES

__all__ = [
    "PAIR_RULES",
    "PairScoreDelta",
    "ShotGrammarEngine",
    "ShotPairRule",
    "pair_score_adjustment",
]
