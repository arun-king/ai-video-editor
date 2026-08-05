"""Decision Engine data models — analysis, decisions, and editing plan."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

from app.services.person_tracking.models import PersonContinuity
from app.services.wedding_knowledge.models import WeddingEventAnnotation


EMOTION_LABELS = (
    "happy",
    "romantic",
    "emotional",
    "calm",
    "celebration",
    "excited",
)


@dataclass
class EmotionFeatures:
    """
    Emotion Detection confidences from Highlight Analysis (0–1 each).

    Not a separate analysis pipeline — populated from highlight `emotions`.
    """

    happy: float = 0.0
    romantic: float = 0.0
    emotional: float = 0.0
    calm: float = 0.0
    celebration: float = 0.0
    excited: float = 0.0
    dominant: str = "calm"
    confidence: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "happy": round(self.happy, 4),
            "romantic": round(self.romantic, 4),
            "emotional": round(self.emotional, 4),
            "calm": round(self.calm, 4),
            "celebration": round(self.celebration, 4),
            "excited": round(self.excited, 4),
            "dominant": self.dominant,
            "confidence": round(self.confidence, 4),
        }

    @classmethod
    def from_mapping(cls, raw: Optional[Dict[str, Any]]) -> "EmotionFeatures":
        data = dict(raw or {})
        vals = {k: float(data.get(k, 0.0) or 0.0) for k in EMOTION_LABELS}
        if not any(vals.values()):
            return cls()
        dominant = max(EMOTION_LABELS, key=lambda k: vals[k])
        return cls(
            happy=vals["happy"],
            romantic=vals["romantic"],
            emotional=vals["emotional"],
            calm=vals["calm"],
            celebration=vals["celebration"],
            excited=vals["excited"],
            dominant=str(data.get("dominant") or dominant),
            confidence=float(data.get("confidence") or vals[dominant]),
        )

    def get(self, key: str, default: float = 0.0) -> float:
        return float(getattr(self, key, default) or default)


@dataclass
class VisualFeatures:
    motion: float = 0.0
    cam_move: str = "unknown"
    faces: int = 0
    smile: float = 0.0
    eye_contact: float = 0.0
    crowd: float = 0.0
    indoor_outdoor: str = "unknown"
    brightness: float = 0.5
    scene_type: str = "general"
    highlight: float = 0.0
    stability: float = 0.7


@dataclass
class MusicFeatures:
    beat_strength: float = 1.0
    bpm: float = 100.0
    section: str = "verse"  # intro|verse|pre-chorus|chorus|drop|bridge|outro
    near_drop: bool = False
    phrase_boundary: bool = False
    ending: bool = False
    # Full-song structure spans from Beat Detection extension (Phase 6)
    structure: List[Dict[str, Any]] = field(default_factory=list)
    section_start: float = 0.0
    section_end: float = 0.0


@dataclass
class StoryFeatures:
    emotional: float = 0.0
    energy: float = 0.0
    romantic: float = 0.0
    celebration: float = 0.0
    dramatic: float = 0.0
    phase_affinity: Dict[str, float] = field(default_factory=dict)


@dataclass
class ClipScores:
    emotion: float = 0.0
    beauty: float = 0.0
    motion: float = 0.0
    highlight: float = 0.0
    smile: float = 0.0
    story_importance: float = 0.0
    energy: float = 0.0
    camera_quality: float = 0.7


@dataclass
class ClipAnalysis:
    clip_id: str
    video_id: str
    source_start: float
    source_end: float
    visual: VisualFeatures = field(default_factory=VisualFeatures)
    music: MusicFeatures = field(default_factory=MusicFeatures)
    story: StoryFeatures = field(default_factory=StoryFeatures)
    scores: ClipScores = field(default_factory=ClipScores)
    confidence: float = 0.6
    labels: List[str] = field(default_factory=list)
    # Person Tracking continuity for Story Planner (not TimelinePlan)
    persons: PersonContinuity = field(default_factory=PersonContinuity)
    # Emotion Detection confidences (from Highlight Analysis)
    emotions: EmotionFeatures = field(default_factory=EmotionFeatures)
    # Wedding Knowledge Engine event (Story Planning priors — not TimelinePlan)
    wedding_event: WeddingEventAnnotation = field(default_factory=WeddingEventAnnotation)

    @property
    def duration(self) -> float:
        return max(0.05, self.source_end - self.source_start)


@dataclass
class TransitionDecision:
    category: str
    name: str
    duration_sec: float
    reasons: List[str] = field(default_factory=list)


@dataclass
class CameraMotionDecision:
    motion: str
    intensity: float
    reasons: List[str] = field(default_factory=list)


@dataclass
class EffectDecision:
    effects: List[str] = field(default_factory=list)
    reasons: List[str] = field(default_factory=list)


@dataclass
class ColorGradeDecision:
    look: str
    strength: float
    scope: str = "timeline_micro"  # timeline_micro | per_clip | none
    reasons: List[str] = field(default_factory=list)


@dataclass
class ClipEditDecision:
    clip_id: str
    video_id: str
    source_start: float
    source_end: float
    timeline_start: float
    timeline_end: float
    story_phase: str
    transition: TransitionDecision
    motion: CameraMotionDecision
    effects: EffectDecision
    playback_speed: float = 1.0
    reasons: List[str] = field(default_factory=list)

    @property
    def timeline_duration(self) -> float:
        return max(0.05, self.timeline_end - self.timeline_start)


@dataclass
class StoryPhasePlan:
    id: str
    label: str
    target_sec: float
    clip_ids: List[str] = field(default_factory=list)
    music_sections: List[str] = field(default_factory=list)
    # Wedding Knowledge Engine — dominant events mapped into this phase (additive)
    event_types: List[str] = field(default_factory=list)
    recommended_pacing: str = ""
    preferred_transition_categories: List[str] = field(default_factory=list)
    preferred_camera_motion: List[str] = field(default_factory=list)
    recommended_clip_duration: float = 0.0


@dataclass
class StoryPlan:
    style_id: str
    phases: List[StoryPhasePlan] = field(default_factory=list)
    # Chronological arc metadata (additive — Story Planning only)
    chronology_mode: str = "style"  # style | blended | footage
    chronology_confidence: float = 0.0
    footage_phase_order: List[str] = field(default_factory=list)


@dataclass
class EditingPlan:
    """Complete creative plan — render must execute this faithfully."""

    style_id: str
    profile_id: str
    music_start: float
    story: StoryPlan
    grade: ColorGradeDecision
    clips: List[ClipEditDecision] = field(default_factory=list)
    decision_trace: List[Dict[str, Any]] = field(default_factory=list)
    meta: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @property
    def total_duration(self) -> float:
        if not self.clips:
            return 0.0
        return max(c.timeline_end for c in self.clips)
