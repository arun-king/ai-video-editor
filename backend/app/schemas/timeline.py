"""Timeline API schemas."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class TimelineGenerateRequest(BaseModel):
    """Configurable clip durations and pacing for timeline generation."""

    style_id: Optional[str] = Field(
        default=None,
        description="Editing style preset id (e.g. luxury_wedding, romantic, cinematic)",
    )
    min_clip_duration: Optional[float] = Field(default=None, ge=0.5, le=30.0)
    max_clip_duration: Optional[float] = Field(default=None, ge=0.5, le=60.0)
    preferred_clip_duration: Optional[float] = Field(default=None, ge=0.5, le=60.0)
    forbid_adjacent_duplicate: bool = True
    max_duration_jump_ratio: Optional[float] = Field(default=None, ge=1.1, le=10.0)
    name: str = "Auto Timeline"


class TimelineClipOut(BaseModel):
    index: int
    sceneId: str
    videoId: Optional[str] = None
    sourceStart: float
    sourceEnd: float
    start: float
    end: float
    duration: float
    beatStart: float
    beatEnd: float
    transition: str
    score: float
    storyPhase: str
    labels: List[str] = []


class TimelineJsonOut(BaseModel):
    version: int = 1
    duration: float
    clipCount: int
    clips: List[TimelineClipOut]
    settings: Dict[str, Any] = {}
    metadata: Dict[str, Any] = {}


class TimelineGenerateResponse(BaseModel):
    project_id: UUID
    timeline_id: UUID
    timeline_json_path: str
    timeline: TimelineJsonOut
