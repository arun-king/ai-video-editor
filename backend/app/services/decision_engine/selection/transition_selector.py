"""
Transition Selector — chooses how this clip joins the previous one.

Unified Decision Flow uses CandidateGenerator → Scorer → Anti-Repetition
inside DecisionOrchestrator. This class is a backward-compatible façade over
``decision_engine.selectors.decide_transition`` for legacy callers.
"""

from __future__ import annotations

import random
from typing import Any, Optional


class TransitionSelector:
    """Commits the transition decision for one clip slot (legacy façade)."""

    def select(
        self,
        *,
        analysis: Any,
        profile: Any,
        music: Any = None,
        story: Any = None,
        history: Any,
        is_first: bool,
        phase: str,
        rng: Optional[random.Random] = None,
    ) -> Any:
        # phase is accepted for API symmetry with other selectors; decide_transition
        # does not take it (music/story/phase owned by orchestrator path).
        del music, story, phase
        from app.services.decision_engine.selectors import decide_transition

        return decide_transition(
            analysis,
            profile,
            history,
            is_first=is_first,
            rng=rng or random.Random(),
        )
