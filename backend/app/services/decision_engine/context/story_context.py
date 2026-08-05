"""
Story Context — read-only narrative world for the current edit.

Thin adapter over ``decision_engine.story`` (single story implementation).
Does not invent arcs or shot grammar.
"""

from __future__ import annotations

from typing import Any, Sequence


class StoryContext:
    """Narrative state derived from a Story Plan."""

    def __init__(
        self,
        *,
        style_id: str = "",
        phases: Sequence[Any] = (),
        story_plan: Any = None,
    ) -> None:
        self.style_id = style_id
        self.phases = list(phases)
        self._story_plan = story_plan

    def phase_at(self, t: float, total_duration: float) -> str:
        """Return the story phase id covering timeline time ``t``."""
        from app.services.decision_engine.story import assign_phase_for_time

        plan = self._require_plan()
        return assign_phase_for_time(plan, t, total_duration)

    def phase_intent(self, phase_id: str) -> dict:
        """Return emotional / energy intent metadata for a phase."""
        from app.services.decision_engine.story import PHASE_LABELS

        # Keep music affinities aligned with story._music_for_phase via score path
        # without importing a private helper: reuse score_clip side-channel later if needed.
        return {
            "id": phase_id,
            "label": PHASE_LABELS.get(phase_id, phase_id.title()),
        }

    def score_clip_for_phase(self, analysis: Any, phase_id: str) -> float:
        """Return how well a clip analysis fits the given phase."""
        from app.services.decision_engine.story import score_clip_for_phase

        return float(score_clip_for_phase(analysis, phase_id))

    def _require_plan(self) -> Any:
        if self._story_plan is not None:
            return self._story_plan
        if self.phases:
            from app.services.decision_engine.models import StoryPlan

            return StoryPlan(style_id=self.style_id or "cinematic", phases=list(self.phases))
        raise NotImplementedError(
            "StoryContext.phase_at requires story_plan= or phases= "
            "(built by decision_engine.story.build_story_plan)."
        )
