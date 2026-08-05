"""Scene detection request/response schemas."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class SceneClip(BaseModel):
    """One detected scene with timing metadata."""

    index: int = Field(..., description="0-based scene index")
    start_time: float = Field(..., description="Scene start in seconds")
    end_time: float = Field(..., description="Scene end in seconds")
    duration: float = Field(..., description="Scene duration in seconds")
    start_frame: Optional[int] = None
    end_frame: Optional[int] = None
    clip_path: Optional[str] = Field(
        default=None,
        description="Path to split scene clip file, if exported",
    )


class SceneDetectionRequest(BaseModel):
    """Optional tuning for scene detection."""

    threshold: float = Field(
        default=27.0,
        ge=1.0,
        le=100.0,
        description="ContentDetector threshold (lower = more sensitive)",
    )
    min_scene_len: float = Field(
        default=0.5,
        ge=0.0,
        description="Minimum scene length in seconds",
    )
    split_clips: bool = Field(
        default=False,
        description="If true, export each scene as a separate video file via FFmpeg",
    )


class SceneDetectionQueuedResponse(BaseModel):
    """Async job acceptance."""

    task_id: str
    analysis_id: UUID
    video_id: UUID
    status: str = "queued"
    message: str = "Scene detection queued"


class SceneDetectionResult(BaseModel):
    """Structured scene detection JSON persisted in PostgreSQL."""

    analysis_id: Optional[UUID] = None
    video_id: UUID
    file_path: str
    scene_count: int
    scenes: List[SceneClip]
    threshold: float
    min_scene_len: float
    video_duration: Optional[float] = None
    status: str = "completed"
    created_at: Optional[datetime] = None


class SceneDetectionStatusResponse(BaseModel):
    """Poll async scene detection job."""

    task_id: str
    status: str  # queued | started | success | failure
    result: Optional[SceneDetectionResult] = None
    error: Optional[str] = None
