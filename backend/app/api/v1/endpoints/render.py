"""Render endpoints — FFmpeg job management for 1080p / 4K exports."""

from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.api.deps import CurrentUser, DBSession
from app.models.project import Project
from app.models.render_job import RenderJob, RenderStatus
from app.schemas.render import RenderJobResponse, RenderStartRequest, RenderStatusResponse
from app.services import render_service
from app.workers.tasks.render import render_project_async

router = APIRouter(prefix="/render", tags=["Render"])


def _assert_owner(db: DBSession, project_id: UUID, user_id) -> Project:
    project = db.get(Project, project_id)
    if project is None or project.owner_id != user_id:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post(
    "/{project_id}/start",
    response_model=RenderJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue FFmpeg render (1080p or 4K)",
)
def start_render(
    project_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    body: RenderStartRequest | None = None,
):
    """
    Queue an FFmpeg render of the active timeline.

    Supports trim/merge, background music, crossfades, fade in/out,
    style presets (grading/motion), and GPU encoding when available.
    """
    from app.services.styles.presets import get_preset, resolve_output_size

    opts = body or RenderStartRequest()

    # Style defaults
    crossfade = 0.5
    fade_in = 1.0
    fade_out = 1.5
    music_volume = 0.85
    fps = opts.fps or 30
    transition_type = "crossfade"
    motion_effect = "none"
    color_grade = None
    aspect_ratio = "16:9"
    width = height = None
    style_id = opts.style_id

    if style_id:
        try:
            style = get_preset(style_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        overrides = style.render_overrides()
        crossfade = overrides["crossfade_duration"]
        fade_in = overrides["fade_in"]
        fade_out = overrides["fade_out"]
        music_volume = overrides["music_volume"]
        fps = opts.fps or overrides["fps"]
        transition_type = overrides["transition_type"]
        motion_effect = overrides["motion_effect"]
        color_grade = overrides["color_grade"]
        aspect_ratio = overrides["aspect_ratio"]
        width, height = resolve_output_size(style, opts.resolution)

    # Explicit request overrides win
    if opts.crossfade_duration is not None:
        crossfade = opts.crossfade_duration
    if opts.fade_in is not None:
        fade_in = opts.fade_in
    if opts.fade_out is not None:
        fade_out = opts.fade_out
    if opts.music_volume is not None:
        music_volume = opts.music_volume

    job = render_service.create_render_job(
        db,
        project_id=project_id,
        user_id=current_user.id,
        resolution=opts.resolution,
        fps=fps,
        crossfade_duration=crossfade,
        fade_in=fade_in,
        fade_out=fade_out,
        music_volume=music_volume,
        prefer_gpu=opts.prefer_gpu,
        include_music=opts.include_music,
        style_id=style_id,
        transition_type=transition_type,
        motion_effect=motion_effect,
        color_grade=color_grade,
        aspect_ratio=aspect_ratio,
        width=width,
        height=height,
    )

    task = render_project_async.delay(str(job.id))
    job.celery_task_id = task.id
    db.commit()
    db.refresh(job)

    return RenderJobResponse(**render_service.job_to_dict(job))


@router.get(
    "/{project_id}/status",
    response_model=RenderStatusResponse,
    summary="Poll render job status / progress",
)
def get_render_status(
    project_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    _assert_owner(db, project_id, current_user.id)
    jobs = db.scalars(
        select(RenderJob)
        .where(RenderJob.project_id == project_id)
        .order_by(RenderJob.queued_at.desc())
        .limit(10)
    ).all()

    if not jobs:
        return RenderStatusResponse(project_id=project_id, status="no_jobs", progress=0.0, jobs=[])

    latest = jobs[0]
    return RenderStatusResponse(
        project_id=project_id,
        status=latest.status.value if hasattr(latest.status, "value") else str(latest.status),
        progress=latest.progress or 0.0,
        jobs=[RenderJobResponse(**render_service.job_to_dict(j)) for j in jobs],
    )


@router.get(
    "/{project_id}/download",
    summary="Download latest completed render",
)
def get_render_download(
    project_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    _assert_owner(db, project_id, current_user.id)
    job = db.scalars(
        select(RenderJob)
        .where(
            RenderJob.project_id == project_id,
            RenderJob.status == RenderStatus.COMPLETED,
        )
        .order_by(RenderJob.completed_at.desc())
        .limit(1)
    ).first()
    if job is None or not job.output_path:
        raise HTTPException(status_code=404, detail="No completed render available")

    path = Path(job.output_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Render file missing on disk")

    return FileResponse(
        path,
        media_type="video/mp4",
        filename=path.name,
    )


@router.get(
    "/jobs/{job_id}",
    response_model=RenderJobResponse,
    summary="Get a specific render job",
)
def get_render_job(
    job_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    job = db.get(RenderJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Render job not found")
    _assert_owner(db, job.project_id, current_user.id)
    return RenderJobResponse(**render_service.job_to_dict(job))
