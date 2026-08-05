"""AIAnalysis ORM model."""

import uuid
from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import DateTime, Float, ForeignKey, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class AnalysisType(str, PyEnum):
    SCENE_DETECTION = "scene_detection"
    FACE_DETECTION = "face_detection"
    POSE_ESTIMATION = "pose_estimation"
    EMOTION_ANALYSIS = "emotion_analysis"
    MOTION_ANALYSIS = "motion_analysis"
    CLIP_SCORING = "clip_scoring"


class AnalysisStatus(str, PyEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class AIAnalysis(Base):
    """Result of an AI analysis pass on a video."""

    __tablename__ = "ai_analyses"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    video_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    analysis_type: Mapped[AnalysisType] = mapped_column(
        SAEnum(AnalysisType), nullable=False
    )
    status: Mapped[AnalysisStatus] = mapped_column(
        SAEnum(AnalysisStatus), default=AnalysisStatus.PENDING, nullable=False
    )
    # Raw results stored as flexible JSONB
    result: Mapped[dict] = mapped_column(JSONB, nullable=True)
    # Overall quality/relevance score 0.0–1.0
    score: Mapped[float] = mapped_column(Float, nullable=True)
    error_message: Mapped[str] = mapped_column(JSONB, nullable=True)

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # ── Relationships ─────────────────────────────────────
    video: Mapped["Video"] = relationship("Video", back_populates="ai_analyses")  # noqa: F821

    def __repr__(self) -> str:
        return f"<AIAnalysis {self.analysis_type} [{self.status}]>"
