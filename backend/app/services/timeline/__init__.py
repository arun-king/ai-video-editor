"""timeline package — intelligent timeline generation algorithm."""

from app.services.timeline.generator import (
    TimelineGeneratorError,
    generate_timeline,
    generate_timeline_json,
    scenes_from_highlights,
    scenes_from_scene_detection,
)
from app.services.timeline.models import Beat, Scene, TimelineConfig, TimelineSegment
from app.services.timeline.validation import TimelineValidationError

__all__ = [
    "Beat",
    "Scene",
    "TimelineConfig",
    "TimelineSegment",
    "TimelineGeneratorError",
    "TimelineValidationError",
    "generate_timeline",
    "generate_timeline_json",
    "scenes_from_highlights",
    "scenes_from_scene_detection",
]
