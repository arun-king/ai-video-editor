"""Shot-pair grammar models — action/reaction sequencing via score deltas."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass(frozen=True)
class ShotPairRule:
    """Biases candidates when previous → current event pairing matches."""

    rule_id: str
    prev_events: tuple[str, ...]
    curr_events: tuple[str, ...]
    prefer_pacing: str  # slow | medium | fast
    prefer_motions: tuple[str, ...]
    avoid_motions: tuple[str, ...]
    prefer_duration_sec: float
    duration_tolerance_sec: float = 1.0
    prefer_transition_categories: tuple[str, ...] = ("soft", "cinematic")
    avoid_transition_categories: tuple[str, ...] = ("flash",)
    weight: float = 1.0
    description: str = ""


@dataclass
class PairScoreDelta:
    adjustment: float = 0.0
    fired_rules: List[str] = field(default_factory=list)
    details: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "adjustment": round(self.adjustment, 4),
            "fired_rules": list(self.fired_rules),
            "details": list(self.details),
        }
