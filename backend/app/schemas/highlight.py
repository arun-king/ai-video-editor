"""Highlight detection request/response schemas."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class SceneSignals(BaseModel):
    """Per-scene detection signal strengths (0.0–1.0)."""

    faces: float = Field(..., ge=0.0, le=1.0)
    smiles: float = Field(..., ge=0.0, le=1.0)
    dancing: float = Field(..., ge=0.0, le=1.0)
    motion: float = Field(..., ge=0.0, le=1.0)
    camera_movement: float = Field(..., ge=0.0, le=1.0)


class EmotionConfidences(BaseModel):
    """Emotion Detection confidences from Highlight Analysis (0.0–1.0)."""

    happy: float = Field(0.0, ge=0.0, le=1.0)
    romantic: float = Field(0.0, ge=0.0, le=1.0)
    emotional: float = Field(0.0, ge=0.0, le=1.0)
    calm: float = Field(0.0, ge=0.0, le=1.0)
    celebration: float = Field(0.0, ge=0.0, le=1.0)
    excited: float = Field(0.0, ge=0.0, le=1.0)


class HighlightClip(BaseModel):
    """A scored scene candidate for the highlight reel."""

    rank: int
    scene_index: int
    start_time: float
    end_time: float
    duration: float
    quality_score: float = Field(..., ge=0.0, le=1.0, description="Weighted highlight quality 0–1")
    signals: SceneSignals
    emotions: Optional[EmotionConfidences] = Field(
        default=None,
        description="Emotion Detection confidences (happy/romantic/emotional/calm/celebration/excited)",
    )
    labels: List[str] = Field(default_factory=list, description="Human-readable tags")
    face_count_avg: float = 0.0
    sample_frames: int = 0


class HighlightDetectionRequest(BaseModel):
    """Options for highlight analysis."""

    top_n: int = Field(default=10, ge=1, le=100, description="Return top N ranked highlights")
    sample_fps: float = Field(default=2.0, ge=0.5, le=10.0, description="Frames sampled per second")
    threshold: float = Field(default=27.0, ge=1.0, le=100.0, description="Scene-cut threshold if scenes missing")
    min_scene_len: float = Field(default=0.5, ge=0.0)
    min_score: float = Field(default=0.0, ge=0.0, le=1.0, description="Drop scenes below this score")


class HighlightDetectionQueuedResponse(BaseModel):
    task_id: str
    analysis_id: UUID
    video_id: UUID
    status: str = "queued"
    message: str = "Highlight detection queued"


class HighlightDetectionResult(BaseModel):
    """Ranked highlights JSON persisted in PostgreSQL."""

    analysis_id: Optional[UUID] = None
    video_id: UUID
    file_path: str
    scene_count: int
    highlight_count: int
    highlights: List[HighlightClip]
    overall_score: float = Field(..., ge=0.0, le=1.0)
    status: str = "completed"
    created_at: Optional[datetime] = None


class HighlightDetectionStatusResponse(BaseModel):
    task_id: str
    status: str
    result: Optional[HighlightDetectionResult] = None
    error: Optional[str] = None
