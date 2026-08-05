"""RenderJob ORM model."""

import uuid
from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class RenderStatus(str, PyEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RenderJob(Base):
    """An FFmpeg render job for a project timeline."""

    __tablename__ = "render_jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Celery task ID for tracking
    celery_task_id: Mapped[str] = mapped_column(String(255), nullable=True, index=True)
    status: Mapped[RenderStatus] = mapped_column(
        SAEnum(RenderStatus), default=RenderStatus.QUEUED, nullable=False
    )

    # Render configuration
    output_format: Mapped[str] = mapped_column(String(20), nullable=False, default="mp4")
    output_resolution: Mapped[str] = mapped_column(String(20), nullable=False, default="1920x1080")
    output_fps: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    render_settings: Mapped[dict] = mapped_column(JSONB, nullable=True)

    # Output
    output_path: Mapped[str] = mapped_column(String(1000), nullable=True)
    output_url: Mapped[str] = mapped_column(String(1000), nullable=True)
    file_size: Mapped[int] = mapped_column(Integer, nullable=True)

    # Progress
    progress: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    error_message: Mapped[str] = mapped_column(Text, nullable=True)

    queued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    # ── Relationships ─────────────────────────────────────
    project: Mapped["Project"] = relationship("Project", back_populates="render_jobs")  # noqa: F821

    def __repr__(self) -> str:
        return f"<RenderJob {self.id} [{self.status}] {self.progress:.0f}%>"
