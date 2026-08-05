"""
Effect Selector — chooses per-clip visual effect stack.

Unified Decision Flow commits effects via CandidateGenerator inside
DecisionOrchestrator. This class façades ``selectors.decide_effects``.
"""

from __future__ import annotations

import random
from typing import Any, Optional


class EffectSelector:
    """Commits effect stack for one clip slot (legacy façade)."""

    def select(
        self,
        *,
        analysis: Any,
        profile: Any,
        music: Any = None,
        story: Any = None,
        history: Any,
        phase: str,
        rng: Optional[random.Random] = None,
    ) -> Any:
        del music, story
        from app.services.decision_engine.selectors import decide_effects

        return decide_effects(
            analysis,
            profile,
            history,
            phase=phase,
            rng=rng or random.Random(),
        )
