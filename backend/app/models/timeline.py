"""Timeline ORM model."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Timeline(Base):
    """
    An auto-generated or manually edited video timeline for a project.
    Clips are stored as a JSONB array of clip objects.
    """

    __tablename__ = "timelines"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, default="Untitled Timeline")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # Timeline data: list of clip objects with timestamps, effects, transitions
    clips: Mapped[dict] = mapped_column(JSONB, nullable=True, default=list)
    # Global timeline settings (duration, aspect ratio, fps, etc.)
    settings: Mapped[dict] = mapped_column(JSONB, nullable=True, default=dict)

    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # ── Relationships ─────────────────────────────────────
    project: Mapped["Project"] = relationship("Project", back_populates="timelines")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Timeline {self.name!r} v{self.version}>"
