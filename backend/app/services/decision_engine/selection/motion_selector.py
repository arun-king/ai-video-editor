"""
Motion Selector — chooses camera motion treatment for a clip.

Unified Decision Flow commits motion via CandidateGenerator inside
DecisionOrchestrator. This class façades ``selectors.decide_motion``.
"""

from __future__ import annotations

import random
from typing import Any, Optional


class MotionSelector:
    """Commits camera motion for one clip slot (legacy façade)."""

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
        from app.services.decision_engine.selectors import decide_motion

        return decide_motion(
            analysis,
            profile,
            history,
            phase=phase,
            rng=rng or random.Random(),
        )
