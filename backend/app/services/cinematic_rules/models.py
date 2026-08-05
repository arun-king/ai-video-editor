"""Cinematic Rules Engine models — moment detection + score adjustments."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Sequence


class CinematicMoment(str, Enum):
    """Moments that should bias edit candidates toward cinematic treatment."""

    EMOTIONAL = "emotional_moments"
    EYE_CONTACT = "eye_contact"
    HUGS = "hugs"
    RING_EXCHANGE = "ring_exchange"
    BRIDE_ENTRY = "bride_entry"
    FIRST_DANCE = "first_dance"


@dataclass(frozen=True)
class CinematicRule:
    """
    One cinematic rule.

    Prefers categories / motions / pacing via score deltas — never assigns a
    hard-coded transition name to a candidate.
    """

    moment: str
    label: str
    # Preferred transition *categories* (soft bias only)
    prefer_transition_categories: tuple[str, ...]
    avoid_transition_categories: tuple[str, ...]
    prefer_motions: tuple[str, ...]
    avoid_motions: tuple[str, ...]
    prefer_pacing: str  # slow | medium | fast
    prefer_duration_sec: float
    duration_tolerance_sec: float = 0.85
    prefer_speed: float = 1.0
    avoid_effects: tuple[str, ...] = ("shake", "flash_white", "zoom_blur")
    weight: float = 1.0  # how strongly this rule adjusts scores when active
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "moment": self.moment,
            "label": self.label,
            "prefer_transition_categories": list(self.prefer_transition_categories),
            "avoid_transition_categories": list(self.avoid_transition_categories),
            "prefer_motions": list(self.prefer_motions),
            "avoid_motions": list(self.avoid_motions),
            "prefer_pacing": self.prefer_pacing,
            "prefer_duration_sec": self.prefer_duration_sec,
            "prefer_speed": self.prefer_speed,
            "avoid_effects": list(self.avoid_effects),
            "weight": self.weight,
            "description": self.description,
        }


@dataclass
class MomentMatch:
    """A cinematic moment detected on the current clip analysis."""

    moment: str
    strength: float  # 0–1
    reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "moment": self.moment,
            "strength": round(self.strength, 4),
            "reasons": list(self.reasons),
        }


@dataclass
class RuleScoreDelta:
    """Signed score adjustment from applying cinematic rules to one candidate."""

    adjustment: float = 0.0
    fired_rules: List[str] = field(default_factory=list)
    details: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "adjustment": round(self.adjustment, 4),
            "fired_rules": list(self.fired_rules),
            "details": list(self.details),
        }
