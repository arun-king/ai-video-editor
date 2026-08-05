"""
Media analysis endpoints — async FFmpeg metadata extraction.

POST /media/analyze              → enqueue analysis, return task_id
GET  /media/analyze/{task_id}    → poll status / receive JSON metadata
GET  /media/videos/{video_id}    → persisted metadata for a Video record
"""

from uuid import UUID

from celery.result import AsyncResult
from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DBSession
from app.models.project import Project
from app.models.video import Video, VideoStatus
from app.schemas.media import (
    AnalyzeMediaRequest,
    AnalyzeMediaResponse,
    MediaAnalysisStatusResponse,
    MediaMetadata,
)
from app.services.media_analysis_service import resolve_media_path
from app.workers.celery_app import celery_app
from app.workers.tasks.metadata import extract_media_metadata

router = APIRouter(prefix="/media", tags=["Media"])


def _enqueue_analysis(
    file_path: str,
    *,
    video_id: str | None = None,
    generate_thumbnail: bool = True,
) -> str:
    task = extract_media_metadata.delay(
        file_path=file_path,
        video_id=video_id,
        generate_thumbnail=generate_thumbnail,
    )
    return task.id


@router.post(
    "/analyze",
    response_model=AnalyzeMediaResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue async FFmpeg media analysis",
)
def analyze_media(
    body: AnalyzeMediaRequest,
    db: DBSession,
    current_user: CurrentUser,
):
    """
    Analyze an uploaded video asynchronously.

    Extracts duration, resolution, FPS, codec, thumbnail, and audio info.
    Poll GET /media/analyze/{task_id} for the JSON result.
    """
    path = resolve_media_path(body.file_path)

    video_id: str | None = None
    if body.video_id is not None:
        video = db.get(Video, body.video_id)
        if video is None:
            raise HTTPException(status_code=404, detail="Video not found")
        _assert_video_owner(db, video, current_user.id)
        video.status = VideoStatus.PROCESSING
        db.commit()
        video_id = str(video.id)

    task_id = _enqueue_analysis(
        str(path),
        video_id=video_id,
        generate_thumbnail=body.generate_thumbnail,
    )
    return AnalyzeMediaResponse(
        task_id=task_id,
        status="queued",
        message="Media analysis queued",
    )


@router.get(
    "/analyze/{task_id}",
    response_model=MediaAnalysisStatusResponse,
    summary="Get async media analysis status / JSON result",
)
def get_analysis_status(task_id: str, current_user: CurrentUser):
    """Return job status. When successful, `result` contains full media metadata JSON."""
    result = AsyncResult(task_id, app=celery_app)

    # Celery states: PENDING, STARTED, SUCCESS, FAILURE, RETRY, REVOKED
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
        return MediaAnalysisStatusResponse(
            task_id=task_id,
            status=mapped,
            result=MediaMetadata(**payload),
        )

    if mapped == "failure":
        error = str(result.result) if result.result else "Analysis failed"
        return MediaAnalysisStatusResponse(
            task_id=task_id,
            status=mapped,
            error=error,
        )

    return MediaAnalysisStatusResponse(task_id=task_id, status=mapped)


@router.get(
    "/videos/{video_id}",
    response_model=MediaMetadata,
    summary="Get persisted media metadata for a video",
)
def get_video_metadata(
    video_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Return stored metadata JSON for a Video after async analysis completes."""
    video = db.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    _assert_video_owner(db, video, current_user.id)

    if video.status not in (VideoStatus.ANALYZED, VideoStatus.PROCESSING, VideoStatus.UPLOADED):
        if video.status == VideoStatus.FAILED:
            raise HTTPException(status_code=422, detail="Video analysis failed")

    extra = video.extra_metadata or {}
    return MediaMetadata(
        file_path=video.file_path,
        duration=video.duration,
        width=video.width,
        height=video.height,
        fps=video.fps,
        codec=video.codec,
        format_name=extra.get("format_name"),
        size_bytes=extra.get("size_bytes") or video.file_size,
        bit_rate=extra.get("bit_rate"),
        thumbnail_path=extra.get("thumbnail_path"),
        thumbnail_url=video.thumbnail_url,
        video=extra.get("video"),
        audio=extra.get("audio") or [],
        has_audio=bool(extra.get("has_audio")),
        has_video=bool(extra.get("has_video") or video.width),
        extra=extra.get("extra") or {},
    )


def _assert_video_owner(db: DBSession, video: Video, user_id) -> None:
    project = db.get(Project, video.project_id)
    if project is None or project.owner_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized for this video")
