"""Upload-related Pydantic schemas."""

import math
from typing import List, Optional
from pydantic import BaseModel, Field


CHUNK_SIZE_DEFAULT = 5 * 1024 * 1024  # 5 MB


class UploadInitRequest(BaseModel):
    filename: str
    file_size: int = Field(..., gt=0, description="Total file size in bytes")
    mime_type: str
    chunk_size: int = Field(
        default=CHUNK_SIZE_DEFAULT,
        ge=512 * 1024,          # min 512 KB
        le=50 * 1024 * 1024,   # max 50 MB
    )

    @property
    def total_chunks(self) -> int:
        return math.ceil(self.file_size / self.chunk_size)


class UploadInitResponse(BaseModel):
    upload_id: str
    total_chunks: int
    chunk_size: int


class ChunkResponse(BaseModel):
    upload_id: str
    chunk_index: int
    received_chunks: int
    total_chunks: int
    is_complete: bool


class CompleteUploadRequest(BaseModel):
    upload_id: str


class UploadCompleteResponse(BaseModel):
    upload_id: str
    filename: str
    file_size: int
    file_path: str
    media_type: str  # "video" | "audio"
    video_id: Optional[str] = None
    music_id: Optional[str] = None
    task_id: Optional[str] = None
    status: Optional[str] = None


class UploadStatusResponse(BaseModel):
    upload_id: str
    filename: str
    received_chunks: int
    total_chunks: int
    is_complete: bool
    percentage: float
