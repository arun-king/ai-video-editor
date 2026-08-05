"""Media analysis request/response schemas."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class AudioStreamInfo(BaseModel):
    """Audio track metadata extracted via ffprobe."""

    index: int
    codec: Optional[str] = None
    sample_rate: Optional[int] = None
    channels: Optional[int] = None
    channel_layout: Optional[str] = None
    bit_rate: Optional[int] = None
    duration: Optional[float] = None
    language: Optional[str] = None


class VideoStreamInfo(BaseModel):
    """Primary video stream metadata."""

    index: int
    codec: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    fps: Optional[float] = None
    bit_rate: Optional[int] = None
    pix_fmt: Optional[str] = None
    duration: Optional[float] = None


class MediaMetadata(BaseModel):
    """Full media analysis result returned as JSON."""

    file_path: str
    duration: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    fps: Optional[float] = None
    codec: Optional[str] = None
    format_name: Optional[str] = None
    size_bytes: Optional[int] = None
    bit_rate: Optional[int] = None
    thumbnail_path: Optional[str] = None
    thumbnail_url: Optional[str] = None
    video: Optional[VideoStreamInfo] = None
    audio: List[AudioStreamInfo] = Field(default_factory=list)
    has_audio: bool = False
    has_video: bool = False
    extra: Dict[str, Any] = Field(default_factory=dict)


class AnalyzeMediaRequest(BaseModel):
    """Request to analyze an uploaded media file."""

    file_path: str = Field(..., description="Absolute or upload-relative path to the media file")
    video_id: Optional[UUID] = Field(
        default=None,
        description="Optional Video record to update after analysis",
    )
    generate_thumbnail: bool = True


class AnalyzeMediaResponse(BaseModel):
    """Async job acceptance response."""

    task_id: str
    status: str = "queued"
    message: str = "Media analysis queued"


class MediaAnalysisStatusResponse(BaseModel):
    """Status / result of an async media analysis job."""

    task_id: str
    status: str  # queued | started | success | failure | revoked
    result: Optional[MediaMetadata] = None
    error: Optional[str] = None
