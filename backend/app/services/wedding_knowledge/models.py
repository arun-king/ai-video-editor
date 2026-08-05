"""Wedding Knowledge Engine models — event taxonomy for Story Planning."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence, Tuple


class WeddingEventType(str, Enum):
    """Recognized wedding events (not generic CV scene types)."""

    GROOM_ENTRY = "groom_entry"
    BRIDE_ENTRY = "bride_entry"
    BARAAT = "baraat"
    HALDI = "haldi"
    MEHENDI = "mehendi"
    PREP = "prep"
    FAMILY_WELCOME = "family_welcome"
    CEREMONY = "ceremony"
    VOWS = "vows"
    PHERAS = "pheras"
    RING_EXCHANGE = "ring_exchange"
    FIRST_LOOK = "first_look"
    COUPLE_PORTRAIT = "couple_portrait"
    BLESSINGS = "blessings"
    GUEST_REACTIONS = "guest_reactions"
    GIFTS = "gifts"
    CAKE_CUTTING = "cake_cutting"
    SANGEET = "sangeet"
    DANCE = "dance"
    RECEPTION = "reception"
    VIDAAI = "vidaai"
    EXIT = "exit"
    GENERAL = "general"


# Story-phase ids used by decision_engine.story
STORY_PHASES = (
    "opening",
    "intro",
    "prep",
    "ceremony",
    "celebration",
    "emotional",
    "dance",
    "highlights",
    "ending",
)


@dataclass(frozen=True)
class WeddingEventKnowledge:
    """
    Canonical knowledge for one wedding event type.

    Every detected event exposes these fields to Story Planning.
    """

    event_type: str
    label: str
    importance: float  # 0–1 narrative importance
    emotional_weight: float  # 0–1 emotional intensity
    recommended_pacing: str  # slow | medium | fast
    preferred_transition_categories: Tuple[str, ...]
    preferred_camera_motion: Tuple[str, ...]
    recommended_clip_duration: float  # seconds
    story_phase: str  # primary story-arc phase
    secondary_phases: Tuple[str, ...] = ()
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_type": self.event_type,
            "label": self.label,
            "importance": round(self.importance, 4),
            "emotional_weight": round(self.emotional_weight, 4),
            "recommended_pacing": self.recommended_pacing,
            "preferred_transition_categories": list(self.preferred_transition_categories),
            "preferred_camera_motion": list(self.preferred_camera_motion),
            "recommended_clip_duration": round(self.recommended_clip_duration, 3),
            "story_phase": self.story_phase,
            "secondary_phases": list(self.secondary_phases),
            "description": self.description,
        }


@dataclass
class WeddingEventAnnotation:
    """
    Per-clip wedding event detection carried on Scene / ClipAnalysis.

    Not written onto TimelinePlan — Story Planning + scoring only.
    """

    event_type: str = WeddingEventType.GENERAL.value
    label: str = "General"
    importance: float = 0.35
    emotional_weight: float = 0.35
    recommended_pacing: str = "medium"
    preferred_transition_categories: List[str] = field(default_factory=lambda: ["cinematic", "soft"])
    preferred_camera_motion: List[str] = field(default_factory=lambda: ["hold", "slow_zoom"])
    recommended_clip_duration: float = 2.8
    story_phase: str = "ceremony"
    secondary_phases: List[str] = field(default_factory=list)
    confidence: float = 0.4
    reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_type": self.event_type,
            "label": self.label,
            "importance": round(self.importance, 4),
            "emotional_weight": round(self.emotional_weight, 4),
            "recommended_pacing": self.recommended_pacing,
            "preferred_transition_categories": list(self.preferred_transition_categories),
            "preferred_camera_motion": list(self.preferred_camera_motion),
            "recommended_clip_duration": round(self.recommended_clip_duration, 3),
            "story_phase": self.story_phase,
            "secondary_phases": list(self.secondary_phases),
            "confidence": round(self.confidence, 4),
            "reasons": list(self.reasons),
        }

    @classmethod
    def from_knowledge(
        cls,
        knowledge: WeddingEventKnowledge,
        *,
        confidence: float = 0.5,
        reasons: Optional[Sequence[str]] = None,
    ) -> "WeddingEventAnnotation":
        return cls(
            event_type=knowledge.event_type,
            label=knowledge.label,
            importance=float(knowledge.importance),
            emotional_weight=float(knowledge.emotional_weight),
            recommended_pacing=knowledge.recommended_pacing,
            preferred_transition_categories=list(knowledge.preferred_transition_categories),
            preferred_camera_motion=list(knowledge.preferred_camera_motion),
            recommended_clip_duration=float(knowledge.recommended_clip_duration),
            story_phase=knowledge.story_phase,
            secondary_phases=list(knowledge.secondary_phases),
            confidence=float(confidence),
            reasons=list(reasons or []),
        )

    @classmethod
    def from_mapping(cls, raw: Optional[Dict[str, Any]]) -> "WeddingEventAnnotation":
        data = dict(raw or {})
        if not data:
            return cls()
        return cls(
            event_type=str(data.get("event_type") or WeddingEventType.GENERAL.value),
            label=str(data.get("label") or "General"),
            importance=float(data.get("importance", 0.35) or 0.35),
            emotional_weight=float(data.get("emotional_weight", 0.35) or 0.35),
            recommended_pacing=str(data.get("recommended_pacing") or "medium"),
            preferred_transition_categories=list(
                data.get("preferred_transition_categories") or ["cinematic", "soft"]
            ),
            preferred_camera_motion=list(
                data.get("preferred_camera_motion") or ["hold", "slow_zoom"]
            ),
            recommended_clip_duration=float(data.get("recommended_clip_duration") or 2.8),
            story_phase=str(data.get("story_phase") or "ceremony"),
            secondary_phases=list(data.get("secondary_phases") or []),
            confidence=float(data.get("confidence", 0.4) or 0.4),
            reasons=list(data.get("reasons") or []),
        )

    def phase_boost(self, phase_id: str) -> float:
        """Affinity boost for Story Planning when this event matches a phase."""
        conf = max(0.0, min(1.0, self.confidence))
        imp = max(0.0, min(1.0, self.importance))
        if phase_id == self.story_phase:
            return 0.55 * conf + 0.35 * imp
        if phase_id in self.secondary_phases:
            return 0.28 * conf + 0.18 * imp
        return 0.0
