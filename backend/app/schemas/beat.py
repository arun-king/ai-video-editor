"""Beat detection request/response schemas."""

from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class BeatDetectionRequest(BaseModel):
    """Request to analyze beats in an uploaded audio file."""

    file_path: str = Field(..., description="Absolute or upload-relative path to the audio file")
    music_id: Optional[UUID] = Field(
        default=None,
        description="Optional Music record to update after beat detection",
    )


class MusicSectionSpan(BaseModel):
    """One musical form section with timestamps (seconds)."""

    label: str = Field(
        ...,
        description="intro|verse|pre-chorus|chorus|bridge|drop|outro",
    )
    start: float = Field(..., ge=0.0)
    end: float = Field(..., ge=0.0)


class BeatDetectionResult(BaseModel):
    """Structured beat analysis JSON (+ optional music structure)."""

    file_path: str
    duration: float = Field(..., description="Song duration in seconds")
    bpm: float = Field(..., description="Estimated beats per minute")
    tempo: float = Field(..., description="Detected tempo (BPM)")
    beat_timestamps: List[float] = Field(
        default_factory=list,
        description="Beat onset times in seconds",
    )
    beat_strengths: List[float] = Field(
        default_factory=list,
        description="Relative musical energy per beat (≈1.0 typical, higher = stronger)",
    )
    beat_count: int = Field(..., description="Number of detected beats")
    sample_rate: int = Field(..., description="Audio sample rate used for analysis")
    sections: List[MusicSectionSpan] = Field(
        default_factory=list,
        description="Music structure sections with start/end timestamps",
    )


class BeatDetectionErrorResponse(BaseModel):
    """Error payload for invalid audio."""

    error: str
    detail: str
    file_path: Optional[str] = None
