"""
Decision selectors package.

Unified Decision Flow (canonical)
---------------------------------
Analysis → Story Planner → DecisionOrchestrator
  (CandidateGenerator → CandidateScorer → AntiRepetition
   → TimelineBuilder → EditorCritic) → TimelinePlan → Renderer

Transition / motion / effect / duration / color are committed inside the
orchestrator via candidates. The selector classes here are thin façades over
``decision_engine.selectors`` for legacy ``plan_edit`` callers.
"""

from __future__ import annotations

from app.services.decision_engine.selection.color_selector import ColorSelector
from app.services.decision_engine.selection.duration_selector import DurationSelector
from app.services.decision_engine.selection.effect_selector import EffectSelector
from app.services.decision_engine.selection.motion_selector import MotionSelector
from app.services.decision_engine.selection.transition_selector import TransitionSelector

__all__ = [
    "TransitionSelector",
    "MotionSelector",
    "EffectSelector",
    "DurationSelector",
    "ColorSelector",
]
