"""
Scene detection endpoints — PySceneDetect scene splitting.

POST /analysis/scenes/{video_id}           → queue async detection, save to PostgreSQL
GET  /analysis/scenes/{video_id}           → latest persisted scenes for a video
GET  /analysis/scenes/task/{task_id}       → poll async job status
GET  /analysis/scenes/result/{analysis_id} → fetch a specific AIAnalysis row
"""

from datetime import datetime, timezone
from uuid import UUID

from celery.result import AsyncResult
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DBSession
from app.models.ai_analysis import AIAnalysis, AnalysisStatus, AnalysisType
from app.models.project import Project
from app.models.video import Video
from app.schemas.scene import (
    SceneClip,
    SceneDetectionQueuedResponse,
    SceneDetectionRequest,
    SceneDetectionResult,
    SceneDetectionStatusResponse,
)
from app.workers.celery_app import celery_app
from app.workers.tasks.scene_detection import detect_scenes_async

router = APIRouter(prefix="/analysis", tags=["Analysis"])


def _assert_video_owner(db: DBSession, video: Video, user_id) -> None:
    project = db.get(Project, video.project_id)
    if project is None or project.owner_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized for this video")


def _result_from_analysis(row: AIAnalysis, video: Video) -> SceneDetectionResult:
    data = row.result or {}
    scenes = [SceneClip(**s) for s in (data.get("scenes") or [])]
    return SceneDetectionResult(
        analysis_id=row.id,
        video_id=row.video_id,
        file_path=data.get("file_path") or video.file_path,
        scene_count=data.get("scene_count", len(scenes)),
        scenes=scenes,
        threshold=data.get("threshold", 27.0),
        min_scene_len=data.get("min_scene_len", 0.5),
        video_duration=data.get("video_duration"),
        status=row.status.value if hasattr(row.status, "value") else str(row.status),
        created_at=row.created_at,
    )


@router.post(
    "/scenes/{video_id}",
    response_model=SceneDetectionQueuedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue PySceneDetect scene detection for a video",
)
def start_scene_detection(
    video_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    body: SceneDetectionRequest | None = None,
):
    """
    Detect scenes in an uploaded video asynchronously.

    Saves start_time, end_time, duration (and optional clip paths) to PostgreSQL
    via the `ai_analyses` table (`analysis_type=scene_detection`).
    """
    opts = body or SceneDetectionRequest()
    video = db.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    _assert_video_owner(db, video, current_user.id)

    analysis = AIAnalysis(
        video_id=video.id,
        analysis_type=AnalysisType.SCENE_DETECTION,
        status=AnalysisStatus.PENDING,
        started_at=datetime.now(timezone.utc),
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    task = detect_scenes_async.delay(
        video_id=str(video.id),
        analysis_id=str(analysis.id),
        threshold=opts.threshold,
        min_scene_len=opts.min_scene_len,
        split_clips=opts.split_clips,
    )

    return SceneDetectionQueuedResponse(
        task_id=task.id,
        analysis_id=analysis.id,
        video_id=video.id,
        status="queued",
        message="Scene detection queued",
    )


@router.get(
    "/scenes/task/{task_id}",
    response_model=SceneDetectionStatusResponse,
    summary="Poll async scene detection job status",
)
def get_scene_task_status(task_id: str, current_user: CurrentUser):
    result = AsyncResult(task_id, app=celery_app)
    state = result.state or "PENDING"
    status_map = {
        "PENDING": "queued",
        "STARTED": "started",
        "RETRY": "started",
        "SUCCESS": "success",
        "FAILURE": "failure",
        "REVOKED": "revoked",
    }
    mapped = status_map.get(state, state.lower())

    if mapped == "success":
        payload = result.result or {}
        scenes = [SceneClip(**s) for s in (payload.get("scenes") or [])]
        return SceneDetectionStatusResponse(
            task_id=task_id,
            status=mapped,
            result=SceneDetectionResult(
                analysis_id=UUID(payload["analysis_id"]) if payload.get("analysis_id") else None,
                video_id=UUID(payload["video_id"]),
                file_path=payload.get("file_path", ""),
                scene_count=payload.get("scene_count", len(scenes)),
                scenes=scenes,
                threshold=payload.get("threshold", 27.0),
                min_scene_len=payload.get("min_scene_len", 0.5),
                video_duration=payload.get("video_duration"),
                status="completed",
            ),
        )

    if mapped == "failure":
        return SceneDetectionStatusResponse(
            task_id=task_id,
            status=mapped,
            error=str(result.result) if result.result else "Scene detection failed",
        )

    return SceneDetectionStatusResponse(task_id=task_id, status=mapped)


@router.get(
    "/scenes/result/{analysis_id}",
    response_model=SceneDetectionResult,
    summary="Get a specific scene-detection analysis by ID",
)
def get_scene_analysis(
    analysis_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    row = db.get(AIAnalysis, analysis_id)
    if row is None or row.analysis_type != AnalysisType.SCENE_DETECTION:
        raise HTTPException(status_code=404, detail="Scene analysis not found")

    video = db.get(Video, row.video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    _assert_video_owner(db, video, current_user.id)

    if row.status != AnalysisStatus.COMPLETED:
        raise HTTPException(
            status_code=409,
            detail=f"Scene detection status: {row.status.value}",
        )

    return _result_from_analysis(row, video)


@router.get(
    "/scenes/{video_id}",
    response_model=SceneDetectionResult,
    summary="Get latest persisted scene detection for a video",
)
def get_video_scenes(
    video_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    video = db.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    _assert_video_owner(db, video, current_user.id)

    stmt = (
        select(AIAnalysis)
        .where(
            AIAnalysis.video_id == video_id,
            AIAnalysis.analysis_type == AnalysisType.SCENE_DETECTION,
        )
        .order_by(AIAnalysis.created_at.desc())
        .limit(1)
    )
    row = db.scalars(stmt).first()
    if row is None:
        raise HTTPException(status_code=404, detail="No scene detection results for this video")

    if row.status == AnalysisStatus.FAILED:
        err = row.error_message or {}
        detail = err.get("error") if isinstance(err, dict) else "Scene detection failed"
        raise HTTPException(status_code=422, detail=detail)

    if row.status != AnalysisStatus.COMPLETED:
        raise HTTPException(
            status_code=409,
            detail=f"Scene detection still {row.status.value}",
        )

    return _result_from_analysis(row, video)
