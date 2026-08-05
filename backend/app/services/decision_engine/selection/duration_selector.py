"""
Duration Selector — chooses how long the clip occupies on the timeline.

Unified Decision Flow commits duration via CandidateGenerator inside
DecisionOrchestrator. This class façades ``selectors.decide_duration``.
"""

from __future__ import annotations

import random
from typing import Any, Optional, Tuple


class DurationSelector:
    """Commits timeline duration for one clip slot (legacy façade)."""

    def select(
        self,
        *,
        analysis: Any,
        profile: Any,
        music: Any = None,
        story: Any = None,
        history: Any = None,
        phase: str,
        remaining: float,
        rng: Optional[random.Random] = None,
    ) -> Tuple[float, Any]:
        del music, story
        from app.services.decision_engine.history import EditHistory
        from app.services.decision_engine.selectors import decide_duration

        hist = history if history is not None else EditHistory()
        duration, meta = decide_duration(
            analysis,
            profile,
            hist,
            remaining=remaining,
            phase=phase,
            rng=rng or random.Random(),
        )
        return float(duration), meta
