"""
Timeline Plan package — render source of truth + builder.

Import models from here. Import ``TimelineBuilder`` from
``timeline_plan.builder`` (or this package) when needed.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.services.decision_engine.timeline_plan.models import (
    BeatAlignment,
    CameraMotionSpec,
    ColorGradeSpec,
    TimelineClipPlan,
    TimelinePlan,
    TransitionSpec,
)

if TYPE_CHECKING:
    from app.services.decision_engine.timeline_plan.builder import TimelineBuilder

__all__ = [
    "BeatAlignment",
    "CameraMotionSpec",
    "ColorGradeSpec",
    "TimelineBuilder",
    "TimelineClipPlan",
    "TimelinePlan",
    "TransitionSpec",
]


def __getattr__(name: str):
    if name == "TimelineBuilder":
        from app.services.decision_engine.timeline_plan.builder import TimelineBuilder as _TB

        return _TB
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
