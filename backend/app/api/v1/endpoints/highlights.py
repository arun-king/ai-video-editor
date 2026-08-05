"""
Highlight detection endpoints — OpenCV + MediaPipe scene scoring.

POST /analysis/highlights/{video_id}           → queue async scoring
GET  /analysis/highlights/task/{task_id}       → poll job
GET  /analysis/highlights/{video_id}           → latest ranked highlights
GET  /analysis/highlights/result/{analysis_id} → specific analysis row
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
from app.schemas.highlight import (
    HighlightClip,
    HighlightDetectionQueuedResponse,
    HighlightDetectionRequest,
    HighlightDetectionResult,
    HighlightDetectionStatusResponse,
    SceneSignals,
)
from app.workers.celery_app import celery_app
from app.workers.tasks.highlight_detection import detect_highlights_async

router = APIRouter(prefix="/analysis", tags=["Highlights"])


def _assert_video_owner(db: DBSession, video: Video, user_id) -> None:
    project = db.get(Project, video.project_id)
    if project is None or project.owner_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized for this video")


def _clip_from_dict(data: dict) -> HighlightClip:
    signals = data.get("signals") or {}
    return HighlightClip(
        rank=int(data.get("rank", 0)),
        scene_index=int(data.get("scene_index", 0)),
        start_time=float(data.get("start_time", 0)),
        end_time=float(data.get("end_time", 0)),
        duration=float(data.get("duration", 0)),
        quality_score=float(data.get("quality_score", 0)),
        signals=SceneSignals(
            faces=float(signals.get("faces", 0)),
            smiles=float(signals.get("smiles", 0)),
            dancing=float(signals.get("dancing", 0)),
            motion=float(signals.get("motion", 0)),
            camera_movement=float(signals.get("camera_movement", 0)),
        ),
        labels=list(data.get("labels") or []),
        face_count_avg=float(data.get("face_count_avg", 0)),
        sample_frames=int(data.get("sample_frames", 0)),
    )


def _result_from_analysis(row: AIAnalysis, video: Video) -> HighlightDetectionResult:
    data = row.result or {}
    highlights = [_clip_from_dict(h) for h in (data.get("highlights") or [])]
    return HighlightDetectionResult(
        analysis_id=row.id,
        video_id=row.video_id,
        file_path=data.get("file_path") or video.file_path,
        scene_count=int(data.get("scene_count") or 0),
        highlight_count=int(data.get("highlight_count") or len(highlights)),
        highlights=highlights,
        overall_score=float(data.get("overall_score") or row.score or 0.0),
        status=row.status.value if hasattr(row.status, "value") else str(row.status),
        created_at=row.created_at,
    )


@router.post(
    "/highlights/{video_id}",
    response_model=HighlightDetectionQueuedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue AI highlight detection for a video",
)
def start_highlight_detection(
    video_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    body: HighlightDetectionRequest | None = None,
):
    """
    Detect faces, smiles, dancing, motion, and camera movement per scene.

    Assigns a quality score and returns ranked highlights (async; results in PostgreSQL).
    """
    opts = body or HighlightDetectionRequest()
    video = db.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    _assert_video_owner(db, video, current_user.id)

    analysis = AIAnalysis(
        video_id=video.id,
        analysis_type=AnalysisType.CLIP_SCORING,
        status=AnalysisStatus.PENDING,
        started_at=datetime.now(timezone.utc),
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    task = detect_highlights_async.delay(
        video_id=str(video.id),
        analysis_id=str(analysis.id),
        top_n=opts.top_n,
        sample_fps=opts.sample_fps,
        threshold=opts.threshold,
        min_scene_len=opts.min_scene_len,
        min_score=opts.min_score,
    )

    return HighlightDetectionQueuedResponse(
        task_id=task.id,
        analysis_id=analysis.id,
        video_id=video.id,
        status="queued",
        message="Highlight detection queued",
    )


@router.get(
    "/highlights/task/{task_id}",
    response_model=HighlightDetectionStatusResponse,
    summary="Poll async highlight detection job",
)
def get_highlight_task_status(task_id: str, current_user: CurrentUser):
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
        highlights = [_clip_from_dict(h) for h in (payload.get("highlights") or [])]
        return HighlightDetectionStatusResponse(
            task_id=task_id,
            status=mapped,
            result=HighlightDetectionResult(
                analysis_id=UUID(payload["analysis_id"]) if payload.get("analysis_id") else None,
                video_id=UUID(payload["video_id"]),
                file_path=payload.get("file_path", ""),
                scene_count=int(payload.get("scene_count") or 0),
                highlight_count=int(payload.get("highlight_count") or len(highlights)),
                highlights=highlights,
                overall_score=float(payload.get("overall_score") or 0.0),
                status="completed",
            ),
        )

    if mapped == "failure":
        return HighlightDetectionStatusResponse(
            task_id=task_id,
            status=mapped,
            error=str(result.result) if result.result else "Highlight detection failed",
        )

    return HighlightDetectionStatusResponse(task_id=task_id, status=mapped)


@router.get(
    "/highlights/result/{analysis_id}",
    response_model=HighlightDetectionResult,
    summary="Get a specific highlight analysis by ID",
)
def get_highlight_analysis(
    analysis_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    row = db.get(AIAnalysis, analysis_id)
    if row is None or row.analysis_type != AnalysisType.CLIP_SCORING:
        raise HTTPException(status_code=404, detail="Highlight analysis not found")

    video = db.get(Video, row.video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    _assert_video_owner(db, video, current_user.id)

    if row.status != AnalysisStatus.COMPLETED:
        raise HTTPException(status_code=409, detail=f"Highlight status: {row.status.value}")

    return _result_from_analysis(row, video)


@router.get(
    "/highlights/{video_id}",
    response_model=HighlightDetectionResult,
    summary="Get latest ranked highlights for a video",
)
def get_video_highlights(
    video_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    video = db.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    _assert_video_owner(db, video, current_user.id)

    row = db.scalars(
        select(AIAnalysis)
        .where(
            AIAnalysis.video_id == video_id,
            AIAnalysis.analysis_type == AnalysisType.CLIP_SCORING,
        )
        .order_by(AIAnalysis.created_at.desc())
        .limit(1)
    ).first()

    if row is None:
        raise HTTPException(status_code=404, detail="No highlight results for this video")

    if row.status == AnalysisStatus.FAILED:
        err = row.error_message or {}
        detail = err.get("error") if isinstance(err, dict) else "Highlight detection failed"
        raise HTTPException(status_code=422, detail=detail)

    if row.status != AnalysisStatus.COMPLETED:
        raise HTTPException(status_code=409, detail=f"Highlight detection still {row.status.value}")

    return _result_from_analysis(row, video)
