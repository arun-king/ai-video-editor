"""
Wedding Knowledge Engine.

Teaches the editor to recognize wedding *events* (bride entry, pheras, vidaai, …)
instead of only generic CV scenes, and feeds those priors into Story Planning.

Does not modify TimelinePlan or rendering.
"""

from __future__ import annotations

from app.services.wedding_knowledge.catalog import (
    STEP_EVENT_HINTS,
    WEDDING_EVENT_KNOWLEDGE,
    get_event_knowledge,
    knowledge_for_step,
)
from app.services.wedding_knowledge.classifier import (
    annotation_from_scene,
    apply_wedding_events_to_scenes,
    apply_wedding_events_to_scenes_safe,
    classify_scene,
)
from app.services.wedding_knowledge.vision import score_events_from_vision
from app.services.wedding_knowledge.models import (
    WeddingEventAnnotation,
    WeddingEventKnowledge,
    WeddingEventType,
)

__all__ = [
    "STEP_EVENT_HINTS",
    "WEDDING_EVENT_KNOWLEDGE",
    "WeddingEventAnnotation",
    "WeddingEventKnowledge",
    "WeddingEventType",
    "annotation_from_scene",
    "apply_wedding_events_to_scenes",
    "apply_wedding_events_to_scenes_safe",
    "classify_scene",
    "get_event_knowledge",
    "knowledge_for_step",
    "score_events_from_vision",
]
