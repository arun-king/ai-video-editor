"""Project render orchestration — timeline → FFmpeg → RenderJob."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.music import Music
from app.models.project import Project, ProjectStatus
from app.models.render_job import RenderJob, RenderStatus
from app.models.timeline import Timeline
from app.models.video import Video
from app.services.render.engine import (
    RenderEngineError,
    RenderOptions,
    clips_from_timeline_json,
    render_timeline,
)
from app.services.timeline.generator import default_timeline_path

logger = logging.getLogger(__name__)


def _assert_owner(db: Session, project_id: UUID, user_id: UUID) -> Project:
    project = db.get(Project, project_id)
    if project is None or project.owner_id != user_id:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _load_timeline_payload(db: Session, project_id: UUID) -> Dict[str, Any]:
    row = db.scalars(
        select(Timeline)
        .where(Timeline.project_id == project_id, Timeline.is_active.is_(True))
        .order_by(Timeline.version.desc())
        .limit(1)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="No active timeline — generate one first")

    json_path = (row.settings or {}).get("timelineJsonPath") or str(default_timeline_path(str(project_id)))
    if Path(json_path).is_file():
        return json.loads(Path(json_path).read_text(encoding="utf-8"))

    return {
        "version": row.version,
        "clips": row.clips or [],
        "duration": (row.settings or {}).get("duration", 0),
        "settings": row.settings or {},
        "metadata": {},
    }


def _video_path_map(db: Session, project_id: UUID) -> Dict[str, str]:
    videos = db.scalars(select(Video).where(Video.project_id == project_id)).all()
    return {str(v.id): v.file_path for v in videos}


def _music_path(db: Session, project_id: UUID) -> Optional[str]:
    music = db.scalars(
        select(Music).where(Music.project_id == project_id).order_by(Music.created_at.desc())
    ).first()
    if music and music.file_path and Path(music.file_path).is_file():
        return music.file_path
    return None


def create_render_job(
    db: Session,
    *,
    project_id: UUID,
    user_id: UUID,
    resolution: str = "1080p",
    fps: int = 30,
    crossfade_duration: float = 0.5,
    fade_in: float = 1.0,
    fade_out: float = 1.5,
    music_volume: float = 0.85,
    prefer_gpu: bool = True,
    include_music: bool = True,
    style_id: Optional[str] = None,
    transition_type: str = "crossfade",
    motion_effect: str = "none",
    color_grade: Optional[Dict[str, Any]] = None,
    aspect_ratio: str = "16:9",
    width: Optional[int] = None,
    height: Optional[int] = None,
) -> RenderJob:
    """Create a queued RenderJob after validating timeline exists."""
    project = _assert_owner(db, project_id, user_id)
    timeline = _load_timeline_payload(db, project_id)
    if not timeline.get("clips"):
        raise HTTPException(status_code=422, detail="Timeline has no clips")

    # Prefer style embedded in timeline.json when style_id not provided
    timeline_style = (timeline.get("settings") or {}).get("style") or {}
    if not style_id and timeline_style.get("id"):
        style_id = timeline_style["id"]
        render_defaults = timeline_style.get("render") or {}
        if color_grade is None:
            color_grade = render_defaults.get("color_grade")
        if motion_effect == "none":
            motion_effect = render_defaults.get("motion_effect", "none")
        if transition_type == "crossfade":
            transition_type = render_defaults.get("transition_type", transition_type)
        aspect_ratio = render_defaults.get("aspect_ratio", aspect_ratio)

    res_label = "3840x2160" if resolution.lower() in ("4k", "2160p", "3840x2160", "uhd") else "1920x1080"
    if aspect_ratio == "9:16":
        res_label = "2160x3840" if "3840" in res_label else "1080x1920"

    music_path = _music_path(db, project_id) if include_music else None
    job = RenderJob(
        project_id=project_id,
        status=RenderStatus.QUEUED,
        output_format="mp4",
        output_resolution=res_label,
        output_fps=fps,
        render_settings={
            "resolution": resolution,
            "crossfade_duration": crossfade_duration,
            "fade_in": fade_in,
            "fade_out": fade_out,
            "music_volume": music_volume,
            "prefer_gpu": prefer_gpu,
            "include_music": include_music,
            "music_path": music_path,
            "style_id": style_id,
            "transition_type": transition_type,
            "motion_effect": motion_effect,
            "color_grade": color_grade,
            "aspect_ratio": aspect_ratio,
            "width": width,
            "height": height,
        },
        progress=0.0,
    )
    db.add(job)
    project.status = ProjectStatus.RENDERING
    db.commit()
    db.refresh(job)
    return job


def execute_render_job(job_id: str, *, on_progress=None) -> dict:
    """
    Run FFmpeg render for a job (called from Celery worker).
    Returns result metadata dict.
    """
    from app.database.session import SessionLocal

    db = SessionLocal()
    try:
        job = db.get(RenderJob, UUID(job_id))
        if job is None:
            raise RenderEngineError(f"RenderJob not found: {job_id}")

        job.status = RenderStatus.RUNNING
        job.started_at = datetime.now(timezone.utc)
        job.progress = 0.01
        db.commit()

        timeline = _load_timeline_payload(db, job.project_id)
        video_paths = _video_path_map(db, job.project_id)
        settings_map = job.render_settings or {}
        clips = clips_from_timeline_json(
            timeline,
            video_paths,
            style_id=settings_map.get("style_id"),
        )

        options = RenderOptions(
            resolution=settings_map.get("resolution") or job.output_resolution or "1080p",
            fps=job.output_fps or 30,
            crossfade_duration=float(settings_map.get("crossfade_duration", 0.5)),
            fade_in=float(settings_map.get("fade_in", 1.0)),
            fade_out=float(settings_map.get("fade_out", 1.5)),
            music_path=settings_map.get("music_path"),
            music_volume=float(settings_map.get("music_volume", 0.85)),
            prefer_gpu=bool(settings_map.get("prefer_gpu", True)),
            transition_type=str(settings_map.get("transition_type") or "crossfade"),
            motion_effect=str(settings_map.get("motion_effect") or "none"),
            color_grade=settings_map.get("color_grade"),
            aspect_ratio=str(settings_map.get("aspect_ratio") or "16:9"),
            width=settings_map.get("width"),
            height=settings_map.get("height"),
        )

        out_dir = Path(settings.upload_dir) / "renders" / str(job.project_id)
        out_dir.mkdir(parents=True, exist_ok=True)
        res_tag = "4k" if "3840" in (job.output_resolution or "") else "1080p"
        output_path = out_dir / f"render_{job.id}_{res_tag}.mp4"

        def _progress(p: float) -> None:
            if on_progress:
                on_progress(p)
            # Throttle DB writes
            if abs(p - (job.progress or 0)) >= 0.05 or p >= 1.0:
                job.progress = round(p * 100.0, 2)
                db.commit()

        result = render_timeline(clips, output_path, options, on_progress=_progress)

        job.status = RenderStatus.COMPLETED
        job.progress = 100.0
        job.output_path = result.output_path
        job.output_url = f"/uploads/renders/{job.project_id}/{output_path.name}"
        job.file_size = result.file_size
        job.completed_at = datetime.now(timezone.utc)
        job.render_settings = {
            **settings_map,
            "encoder": result.encoder,
            "gpu_accelerated": result.gpu_accelerated,
            "duration": result.duration,
            "width": result.width,
            "height": result.height,
        }

        project = db.get(Project, job.project_id)
        if project is not None:
            project.status = ProjectStatus.COMPLETED

        db.commit()
        return {
            "job_id": str(job.id),
            "output_path": result.output_path,
            "output_url": job.output_url,
            "encoder": result.encoder,
            "gpu_accelerated": result.gpu_accelerated,
            "resolution": result.resolution,
            "file_size": result.file_size,
            "duration": result.duration,
        }
    except Exception as exc:
        logger.exception("Render job %s failed", job_id)
        try:
            job = db.get(RenderJob, UUID(job_id))
            if job is not None:
                job.status = RenderStatus.FAILED
                job.error_message = str(exc)[:2000]
                job.completed_at = datetime.now(timezone.utc)
                project = db.get(Project, job.project_id)
                if project is not None:
                    project.status = ProjectStatus.FAILED
                db.commit()
        except Exception:
            db.rollback()
        raise
    finally:
        db.close()


def job_to_dict(job: RenderJob) -> dict:
    settings_map = job.render_settings or {}
    return {
        "job_id": job.id,
        "project_id": job.project_id,
        "task_id": job.celery_task_id,
        "status": job.status.value if hasattr(job.status, "value") else str(job.status),
        "progress": job.progress,
        "resolution": job.output_resolution,
        "output_path": job.output_path,
        "output_url": job.output_url,
        "file_size": job.file_size,
        "encoder": settings_map.get("encoder"),
        "gpu_accelerated": settings_map.get("gpu_accelerated"),
        "error_message": job.error_message,
        "queued_at": job.queued_at,
        "started_at": job.started_at,
        "completed_at": job.completed_at,
    }
