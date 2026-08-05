"""Person Tracking data models — project-scoped identities and roles."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence


class PersonRole(str, Enum):
    """Story roles tracked within a single uploaded project."""

    BRIDE = "bride"
    GROOM = "groom"
    FAMILY = "family"
    GUESTS = "guests"


ROLE_ORDER: tuple[str, ...] = (
    PersonRole.BRIDE.value,
    PersonRole.GROOM.value,
    PersonRole.FAMILY.value,
    PersonRole.GUESTS.value,
)


@dataclass
class FaceObservation:
    """One face sighting inside the current project (no external identity)."""

    observation_id: str
    video_id: str
    timestamp: float
    bbox: tuple[float, float, float, float]  # x, y, w, h normalized 0-1
    embedding: List[float]
    area: float = 0.0
    centrality: float = 0.0
    confidence: float = 0.0
    scene_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "observation_id": self.observation_id,
            "video_id": self.video_id,
            "timestamp": round(self.timestamp, 3),
            "bbox": [round(v, 4) for v in self.bbox],
            "area": round(self.area, 4),
            "centrality": round(self.centrality, 4),
            "confidence": round(self.confidence, 4),
            "scene_id": self.scene_id,
            # embeddings omitted from default serialize (large); available in-memory
        }


@dataclass
class PersonTrack:
    """Stable person identity within the current project only."""

    person_id: str
    role: str = PersonRole.GUESTS.value
    role_confidence: float = 0.0
    observation_ids: List[str] = field(default_factory=list)
    video_ids: List[str] = field(default_factory=list)
    scene_ids: List[str] = field(default_factory=list)
    appearance_count: int = 0
    mean_area: float = 0.0
    mean_centrality: float = 0.0
    prominence: float = 0.0
    prototype_embedding: List[float] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        # Keep payload small for side artifacts
        d.pop("prototype_embedding", None)
        d["mean_area"] = round(self.mean_area, 4)
        d["mean_centrality"] = round(self.mean_centrality, 4)
        d["prominence"] = round(self.prominence, 4)
        d["role_confidence"] = round(self.role_confidence, 4)
        return d


@dataclass
class PersonContinuity:
    """
    Per-clip person continuity exposed to the Story Planner.

    Carried on ClipAnalysis (and mirrored on Scene) — not on TimelinePlan.
    """

    person_ids: List[str] = field(default_factory=list)
    roles: List[str] = field(default_factory=list)
    has_bride: bool = False
    has_groom: bool = False
    has_family: bool = False
    has_guests: bool = False
    primary_role: Optional[str] = None
    continuity_score: float = 0.0
    role_weights: Dict[str, float] = field(default_factory=dict)
    couple_present: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "person_ids": list(self.person_ids),
            "roles": list(self.roles),
            "has_bride": self.has_bride,
            "has_groom": self.has_groom,
            "has_family": self.has_family,
            "has_guests": self.has_guests,
            "primary_role": self.primary_role,
            "continuity_score": round(self.continuity_score, 4),
            "role_weights": {k: round(float(v), 4) for k, v in self.role_weights.items()},
            "couple_present": self.couple_present,
        }


@dataclass
class ProjectPersonGraph:
    """
    All people detected inside one uploaded project / generate run.

    Identity matching is scoped to this graph — never to an external gallery.
    """

    project_id: Optional[str] = None
    step_id: Optional[str] = None
    event_type: Optional[str] = None
    tracks: List[PersonTrack] = field(default_factory=list)
    observations: List[FaceObservation] = field(default_factory=list)
    scene_persons: Dict[str, PersonContinuity] = field(default_factory=dict)
    role_map: Dict[str, str] = field(default_factory=dict)  # person_id → role
    meta: Dict[str, Any] = field(default_factory=dict)

    def track_by_id(self, person_id: str) -> Optional[PersonTrack]:
        for t in self.tracks:
            if t.person_id == person_id:
                return t
        return None

    def tracks_for_role(self, role: str) -> List[PersonTrack]:
        key = str(role).lower()
        return [t for t in self.tracks if t.role == key]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema": "person_tracking.v1",
            "project_id": self.project_id,
            "step_id": self.step_id,
            "event_type": self.event_type,
            "track_count": len(self.tracks),
            "observation_count": len(self.observations),
            "role_map": dict(self.role_map),
            "tracks": [t.to_dict() for t in self.tracks],
            "scene_persons": {k: v.to_dict() for k, v in self.scene_persons.items()},
            "meta": dict(self.meta),
        }


def empty_continuity() -> PersonContinuity:
    return PersonContinuity()


def merge_role_lists(roles: Sequence[str]) -> List[str]:
    seen = set()
    out: List[str] = []
    for role in ROLE_ORDER:
        if role in roles and role not in seen:
            out.append(role)
            seen.add(role)
    for r in roles:
        key = str(r).lower()
        if key not in seen and key in ROLE_ORDER:
            out.append(key)
            seen.add(key)
    return out
