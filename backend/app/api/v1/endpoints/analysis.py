"""Analysis endpoints — project-level AI pipeline triggers and status."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DBSession
from app.models.ai_analysis import AIAnalysis, AnalysisType
from app.models.project import Project
from app.models.video import Video
from app.schemas.scene import SceneDetectionRequest
from app.workers.tasks.scene_detection import detect_scenes_async
from app.models.ai_analysis import AnalysisStatus
from datetime import datetime, timezone

router = APIRouter(prefix="/analysis", tags=["Analysis"])


@router.post("/{project_id}/start", status_code=status.HTTP_202_ACCEPTED)
def start_analysis(
    project_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    body: SceneDetectionRequest | None = None,
):
    """
    Trigger AI analysis pipeline for all videos in a project.
    Currently queues scene detection per video; more stages can be added later.
    """
    project = db.get(Project, project_id)
    if project is None or project.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Project not found")

    opts = body or SceneDetectionRequest()
    videos = db.scalars(select(Video).where(Video.project_id == project_id)).all()
    if not videos:
        raise HTTPException(status_code=404, detail="No videos in this project")

    queued = []
    for video in videos:
        analysis = AIAnalysis(
            video_id=video.id,
            analysis_type=AnalysisType.SCENE_DETECTION,
            status=AnalysisStatus.PENDING,
            started_at=datetime.now(timezone.utc),
        )
        db.add(analysis)
        db.flush()

        task = detect_scenes_async.delay(
            video_id=str(video.id),
            analysis_id=str(analysis.id),
            threshold=opts.threshold,
            min_scene_len=opts.min_scene_len,
            split_clips=opts.split_clips,
        )
        queued.append({
            "video_id": str(video.id),
            "analysis_id": str(analysis.id),
            "task_id": task.id,
        })

    db.commit()
    return {
        "message": "Scene detection queued for project videos",
        "project_id": str(project_id),
        "jobs": queued,
    }


@router.get("/{project_id}/status")
def get_analysis_status(
    project_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Return scene-detection analysis status for all videos in a project."""
    project = db.get(Project, project_id)
    if project is None or project.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Project not found")

    videos = db.scalars(select(Video).where(Video.project_id == project_id)).all()
    video_ids = [v.id for v in videos]

    results = []
    if video_ids:
        rows = db.scalars(
            select(AIAnalysis)
            .where(
                AIAnalysis.video_id.in_(video_ids),
                AIAnalysis.analysis_type == AnalysisType.SCENE_DETECTION,
            )
            .order_by(AIAnalysis.created_at.desc())
        ).all()

        # Keep latest analysis per video
        seen = set()
        for row in rows:
            if row.video_id in seen:
                continue
            seen.add(row.video_id)
            results.append({
                "video_id": str(row.video_id),
                "analysis_id": str(row.id),
                "status": row.status.value,
                "scene_count": (row.result or {}).get("scene_count"),
                "completed_at": row.completed_at.isoformat() if row.completed_at else None,
            })

    overall = "not_started"
    if results:
        statuses = {r["status"] for r in results}
        if statuses == {"completed"}:
            overall = "completed"
        elif "failed" in statuses and statuses <= {"failed", "completed"}:
            overall = "partial_failure"
        elif "running" in statuses or "pending" in statuses:
            overall = "running"
        else:
            overall = "in_progress"

    return {
        "project_id": str(project_id),
        "status": overall,
        "results": results,
    }
