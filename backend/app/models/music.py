"""Music ORM model."""

import uuid
from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, String, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class MusicStatus(str, PyEnum):
    UPLOADING = "uploading"
    UPLOADED = "uploaded"
    ANALYZING = "analyzing"
    ANALYZED = "analyzed"
    FAILED = "failed"


class Music(Base):
    """A music track associated with a project for beat detection."""

    __tablename__ = "music"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=True)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=True)

    # Audio metadata
    duration: Mapped[float] = mapped_column(Float, nullable=True)
    bpm: Mapped[float] = mapped_column(Float, nullable=True)
    key: Mapped[str] = mapped_column(String(20), nullable=True)
    # Beat timestamps stored as JSON array of floats
    beats: Mapped[dict] = mapped_column(JSONB, nullable=True)

    status: Mapped[MusicStatus] = mapped_column(
        SAEnum(MusicStatus), default=MusicStatus.UPLOADING, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # ── Relationships ─────────────────────────────────────
    project: Mapped["Project"] = relationship("Project", back_populates="music_tracks")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Music {self.original_filename!r} bpm={self.bpm}>"
