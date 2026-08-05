"""models package — import all models to register them with SQLAlchemy."""

from app.models.user import User, UserRole  # noqa: F401
from app.models.project import Project, ProjectStatus  # noqa: F401
from app.models.video import Video, VideoStatus  # noqa: F401
from app.models.music import Music, MusicStatus  # noqa: F401
from app.models.ai_analysis import AIAnalysis, AnalysisType, AnalysisStatus  # noqa: F401
from app.models.timeline import Timeline  # noqa: F401
from app.models.render_job import RenderJob, RenderStatus  # noqa: F401

__all__ = [
    "User",
    "UserRole",
    "Project",
    "ProjectStatus",
    "Video",
    "VideoStatus",
    "Music",
    "MusicStatus",
    "AIAnalysis",
    "AnalysisType",
    "AnalysisStatus",
    "Timeline",
    "RenderJob",
    "RenderStatus",
]
