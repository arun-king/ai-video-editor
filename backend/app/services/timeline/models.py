"""
Intelligent Timeline Generation — data structures and config.

Based on: AI Intelligent Timeline Generation Algorithm
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class TimelineConfig:
    """Tunable pacing / duration / scoring parameters."""

    # Clip duration bounds (seconds) — cuts stay beat-aligned within these
    min_clip_duration: float = 1.5
    max_clip_duration: float = 4.0
    preferred_clip_duration: float = 2.5

    # How many recent scene IDs are banned (anti-repetition)
    recent_history_size: int = 3
    # Hard ban on adjacent duplicate scene IDs
    forbid_adjacent_duplicate: bool = True

    # Smooth pacing: consecutive clip duration ratio soft limits
    max_duration_jump_ratio: float = 2.0

    # Scoring weights (must sum ~1.0)
    weight_highlight: float = 0.35
    weight_emotion: float = 0.20
    weight_motion: float = 0.15
    weight_freshness: float = 0.20
    weight_story_fit: float = 0.10

    # Story phase boundaries as fractions of total music duration
    intro_end: float = 0.15
    rising_end: float = 0.45
    climax_end: float = 0.80
    # remainder = outro

    # Prefer higher motion/energy in climax
    climax_motion_bonus: float = 0.15
    intro_face_bonus: float = 0.10


@dataclass
class Beat:
    id: int
    timestamp: float
    strength: float = 1.0
    section: str = "verse"  # intro|verse|pre-chorus|chorus|bridge|drop|outro


@dataclass
class Scene:
    id: str
    start: float
    end: float
    duration: float
    highlight: float = 0.0
    motion: float = 0.0
    emotion: float = 0.0  # e.g. smiles / positive affect
    type: str = "general"  # faces|smiles|dancing|motion|ambient|…
    used_count: int = 0
    video_id: Optional[str] = None
    labels: List[str] = field(default_factory=list)
    # Optional highlight-analysis enrichment (defaults keep older callers working)
    face_count: float = 0.0
    camera_movement: float = 0.0
    visual_quality: float = 0.0
    # Optional Person Tracking enrichment (project-scoped; not TimelinePlan)
    person_ids: List[str] = field(default_factory=list)
    person_roles: List[str] = field(default_factory=list)
    person_continuity: float = 0.0
    has_bride: bool = False
    has_groom: bool = False
    has_family: bool = False
    has_guests: bool = False
    couple_present: bool = False
    # Emotion Detection confidences (happy/romantic/emotional/calm/celebration/excited)
    emotions: Dict[str, float] = field(default_factory=dict)
    # Wedding Knowledge Engine enrichment (not TimelinePlan)
    wedding_event: str = "general"
    wedding_event_label: str = "General"
    wedding_importance: float = 0.35
    wedding_emotional_weight: float = 0.35
    wedding_pacing: str = "medium"
    wedding_transition_categories: List[str] = field(default_factory=list)
    wedding_camera_motion: List[str] = field(default_factory=list)
    wedding_clip_duration: float = 2.8
    wedding_story_phase: str = "ceremony"
    wedding_secondary_phases: List[str] = field(default_factory=list)
    wedding_event_confidence: float = 0.0
    wedding_event_reasons: List[str] = field(default_factory=list)
    wedding_event_data: Dict[str, Any] = field(default_factory=dict)
    # Vision-derived wedding cues from Highlight Analysis (MediaPipe)
    vision_signals: Dict[str, float] = field(default_factory=dict)


@dataclass
class TimelineSegment:
    scene_id: str
    # Source in/out points within the scene media
    source_start: float
    source_end: float
    # Timeline placement (beat-aligned)
    timeline_start: float
    timeline_end: float
    beat_start: float
    beat_end: float
    transition: str = "cut"
    transition_duration: float = 0.0
    motion_effect: str = "hold"
    motion_intensity: float = 1.0
    visual_effects: List[str] = field(default_factory=list)
    beat_strength: float = 1.0
    score: float = 0.0
    story_phase: str = "rising"
    video_id: Optional[str] = None
    labels: List[str] = field(default_factory=list)

    @property
    def duration(self) -> float:
        return max(0.0, self.timeline_end - self.timeline_start)


@dataclass
class BeatInterval:
    index: int
    start: float
    end: float
    duration: float
    beat_ids: List[int]
    section: str
    strength: float
