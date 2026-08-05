"""
Color Selector — chooses timeline / clip color grade.

Unified Decision Flow commits grade via CandidateGenerator + orchestrator
timeline grade. This class façades ``selectors.decide_grade``.
"""

from __future__ import annotations

from typing import Any


class ColorSelector:
    """Commits color grade (legacy façade)."""

    def select_timeline_grade(self, *, profile: Any) -> Any:
        from app.services.decision_engine.selectors import decide_grade

        return decide_grade(profile)

    def select_clip_grade(self, *, profile: Any, analysis: Any = None) -> Any:
        del analysis
        return self.select_timeline_grade(profile=profile)
