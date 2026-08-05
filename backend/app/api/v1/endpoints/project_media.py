"""List videos and music belonging to a project (for the timeline UI)."""

from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from app.api.deps import DBSession
from app.models.music import Music
from app.models.project import Project
from app.models.video import Video
from app.services.demo_project import ensure_demo_user

router = APIRouter(prefix="/projects", tags=["Project Media"])


class ProjectVideoOut(BaseModel):
    id: str
    project_id: str
    filename: str
    original_filename: str
    file_path: str
    url: str
    file_size: int | None = None
    mime_type: str | None = None
    duration: float | None = None
    width: int | None = None
    height: int | None = None
    thumbnail_url: str | None = None
    status: str

    class Config:
        from_attributes = True


class ProjectMusicOut(BaseModel):
    id: str
    project_id: str
    filename: str
    original_filename: str
    file_path: str
    url: str
    file_size: int | None = None
    mime_type: str | None = None
    duration: float | None = None
    bpm: float | None = None
    status: str

    class Config:
        from_attributes = True


class ProjectMediaOut(BaseModel):
    project_id: str
    videos: list[ProjectVideoOut]
    music: list[ProjectMusicOut]


def _public_url(file_path: str) -> str:
    """Map a stored disk path to the StaticFiles mount URL (/uploads/...)."""
    from urllib.parse import quote

    normalized = file_path.replace("\\", "/")
    idx = normalized.lower().find("uploads/")
    relative = normalized[idx:] if idx >= 0 else f"uploads/{normalized.lstrip('/')}"
    segments = [quote(part, safe="") for part in relative.strip("/").split("/") if part]
    return "/" + "/".join(segments)


@router.get("/{project_id}/media", response_model=ProjectMediaOut)
def get_project_media(project_id: UUID, db: DBSession):
    """Return all uploaded videos and music tracks for a project."""
    user = ensure_demo_user(db)
    project = db.get(Project, project_id)
    if not project or project.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found")

    videos = db.scalars(
        select(Video).where(Video.project_id == project_id).order_by(Video.created_at.asc())
    ).all()
    tracks = db.scalars(
        select(Music).where(Music.project_id == project_id).order_by(Music.created_at.asc())
    ).all()

    return ProjectMediaOut(
        project_id=str(project_id),
        videos=[
            ProjectVideoOut(
                id=str(v.id),
                project_id=str(v.project_id),
                filename=v.filename,
                original_filename=v.original_filename,
                file_path=v.file_path,
                url=_public_url(v.file_path),
                file_size=v.file_size,
                mime_type=v.mime_type,
                duration=v.duration,
                width=v.width,
                height=v.height,
                thumbnail_url=v.thumbnail_url,
                status=v.status.value if hasattr(v.status, "value") else str(v.status),
            )
            for v in videos
        ],
        music=[
            ProjectMusicOut(
                id=str(m.id),
                project_id=str(m.project_id),
                filename=m.filename,
                original_filename=m.original_filename,
                file_path=m.file_path,
                url=_public_url(m.file_path),
                file_size=m.file_size,
                mime_type=m.mime_type,
                duration=m.duration,
                bpm=m.bpm,
                status=m.status.value if hasattr(m.status, "value") else str(m.status),
            )
            for m in tracks
        ],
    )
