"""Render API schemas."""

from datetime import datetime
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class RenderStartRequest(BaseModel):
    resolution: Literal["1080p", "4k", "1920x1080", "3840x2160"] = "1080p"
    fps: Optional[int] = Field(default=None, ge=24, le=60)
    style_id: Optional[str] = Field(
        default=None,
        description="Apply editing style (transitions, grading, motion, music sync defaults)",
    )
    crossfade_duration: Optional[float] = Field(default=None, ge=0.0, le=3.0)
    fade_in: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    fade_out: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    music_volume: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    prefer_gpu: bool = True
    include_music: bool = True


class RenderJobResponse(BaseModel):
    job_id: UUID
    project_id: UUID
    task_id: Optional[str] = None
    status: str
    progress: float = 0.0
    resolution: str
    output_path: Optional[str] = None
    output_url: Optional[str] = None
    file_size: Optional[int] = None
    encoder: Optional[str] = None
    gpu_accelerated: Optional[bool] = None
    error_message: Optional[str] = None
    queued_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class RenderStatusResponse(BaseModel):
    project_id: UUID
    status: str
    progress: float = 0.0
    jobs: List[RenderJobResponse] = []
