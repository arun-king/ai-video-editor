"""API for guided event-step wizard (wedding / birthday / ear piercing)."""

from __future__ import annotations

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, DBSession
from app.models.music import Music
from app.models.video import Video
from app.services.demo_project import ensure_demo_user
from app.services.event_steps.catalog import get_event, list_events
from app.services.event_steps import session as step_session
from app.services.event_steps.generate import generate_step_render
from app.services.event_steps.stitch import stitch_approved_steps

router = APIRouter(prefix="/event-steps", tags=["Event Steps"])


class StartSessionBody(BaseModel):
    event_type: str = Field(..., description="wedding | birthday | ear_piercing")
    style_id: Optional[str] = None


class BindMediaBody(BaseModel):
    video_id: Optional[UUID] = None
    video_ids: Optional[List[UUID]] = Field(
        default=None,
        description="One or more video clip IDs for this step (preferred).",
    )
    music_id: Optional[UUID] = None
    style_id: Optional[str] = None


class GenerateStepBody(BaseModel):
    style_id: Optional[str] = None
    resolution: str = "1080p"


@router.get("/catalog")
def catalog():
    """List event types and their step definitions."""
    events = []
    for row in list_events():
        full = get_event(row["id"])
        events.append({**row, "steps": full["steps"]})
    return {"events": events}


@router.get("/{project_id}")
def get_session(project_id: UUID, db: DBSession, current_user: CurrentUser):
    ensure_demo_user(db)
    session = step_session.load_session(project_id)
    if not session:
        raise HTTPException(status_code=404, detail="No event session for this project")
    return session


@router.post("/{project_id}/start")
def start_session(
    project_id: UUID,
    body: StartSessionBody,
    db: DBSession,
    current_user: CurrentUser,
):
    """Create or reset a guided session for an event type."""
    ensure_demo_user(db)
    try:
        get_event(body.event_type)
    except KeyError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    session = step_session.create_session(
        project_id,
        event_type=body.event_type,
        style_id=body.style_id,
    )
    return session


@router.put("/{project_id}/steps/{step_id}/media")
def bind_media(
    project_id: UUID,
    step_id: str,
    body: BindMediaBody,
    db: DBSession,
    current_user: CurrentUser,
):
    """Attach one or more video clips + one song to the current unlocked step."""
    ensure_demo_user(db)
    session = step_session.load_session(project_id)
    if not session:
        raise HTTPException(status_code=404, detail="Start an event session first")

    id_list: List[UUID] = []
    if body.video_ids:
        id_list.extend(body.video_ids)
    if body.video_id and body.video_id not in id_list:
        id_list.append(body.video_id)

    videos_payload = None
    video_path = None
    primary_video_id = None
    if id_list:
        videos_payload = []
        seen: set[str] = set()
        for vid in id_list:
            key = str(vid)
            if key in seen:
                continue
            seen.add(key)
            video = db.get(Video, vid)
            if video is None or video.project_id != project_id:
                raise HTTPException(status_code=404, detail=f"Video not found in this project: {vid}")
            name = getattr(video, "original_filename", None) or getattr(video, "filename", None)
            videos_payload.append(
                {
                    "id": key,
                    "path": video.file_path,
                    "name": name,
                }
            )
        if videos_payload:
            primary_video_id = videos_payload[0]["id"]
            video_path = videos_payload[0]["path"]

    music_path = None
    if body.music_id:
        music = db.get(Music, body.music_id)
        if music is None or music.project_id != project_id:
            raise HTTPException(status_code=404, detail="Music not found in this project")
        music_path = music.file_path

    try:
        session = step_session.update_step_media(
            session,
            step_id,
            video_id=primary_video_id,
            music_id=str(body.music_id) if body.music_id else None,
            video_path=video_path,
            music_path=music_path,
            style_id=body.style_id,
            videos=videos_payload,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return session


@router.post("/{project_id}/steps/{step_id}/generate")
def generate_step(
    project_id: UUID,
    step_id: str,
    db: DBSession,
    current_user: CurrentUser,
    body: GenerateStepBody | None = None,
):
    """Generate a preview for one step (one or more clips + one song)."""
    ensure_demo_user(db)
    opts = body or GenerateStepBody()
    try:
        return generate_step_render(
            project_id,
            step_id,
            style_id=opts.style_id,
            resolution=opts.resolution,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (ValueError, KeyError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Step generate failed: {exc}") from exc


@router.post("/{project_id}/steps/{step_id}/approve")
def approve(
    project_id: UUID,
    step_id: str,
    db: DBSession,
    current_user: CurrentUser,
):
    """Approve current step preview — unlocks the next step only."""
    ensure_demo_user(db)
    session = step_session.load_session(project_id)
    if not session:
        raise HTTPException(status_code=404, detail="No event session")
    try:
        return step_session.approve_step(session, step_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{project_id}/final")
def build_final(project_id: UUID, db: DBSession, current_user: CurrentUser):
    """Stitch all approved steps into one final reel with soft blends."""
    ensure_demo_user(db)
    try:
        return stitch_approved_steps(project_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Final stitch failed: {exc}") from exc
