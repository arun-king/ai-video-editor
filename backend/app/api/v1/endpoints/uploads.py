"""
Upload endpoints — chunked multipart upload for video and audio files.

Flow:
  1. POST /{type}/{project_id}/init     → receive upload_id + total_chunks
  2. POST /{type}/{project_id}/chunk    → send each 5 MB chunk (FormData)
  3. POST /{type}/{project_id}/complete → assemble chunks into final file
  4. DELETE /{upload_id}               → cancel + cleanup

On video complete: creates a Video row and enqueues async FFmpeg metadata extraction.
"""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, File, Form, UploadFile, status

from app.api.deps import DBSession
from app.models.music import Music, MusicStatus
from app.models.video import Video, VideoStatus
from app.schemas.upload import (
    ChunkResponse,
    CompleteUploadRequest,
    UploadCompleteResponse,
    UploadInitRequest,
    UploadInitResponse,
    UploadStatusResponse,
)
from app.services import upload_service
from app.services.demo_project import ensure_project
from app.workers.tasks.beat_detection import detect_beats_async
from app.workers.tasks.metadata import extract_media_metadata

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/uploads", tags=["Uploads"])


# ── Shared helpers ─────────────────────────────────────────────

def _init(db: DBSession, project_id: str, body: UploadInitRequest, media_type: str) -> UploadInitResponse:
    resolved = ensure_project(db, project_id)
    result = upload_service.init_session(
        project_id=str(resolved),
        filename=body.filename,
        file_size=body.file_size,
        mime_type=body.mime_type,
        chunk_size=body.chunk_size,
        media_type=media_type,
    )
    return UploadInitResponse(**result)


async def _chunk(upload_id: str, chunk_index: int, chunk: UploadFile) -> ChunkResponse:
    result = await upload_service.save_chunk(upload_id, chunk_index, chunk)
    return ChunkResponse(**result)


def _complete(body: CompleteUploadRequest) -> dict:
    return upload_service.assemble(body.upload_id)


def _enqueue(task_fn, **task_kwargs) -> str | None:
    """Enqueue a Celery task; return None if the broker is unavailable."""
    try:
        async_result = task_fn.delay(**task_kwargs)
        return async_result.id
    except Exception as exc:  # noqa: BLE001
        name = getattr(task_fn, "name", repr(task_fn))
        logger.warning("Failed to enqueue %s: %s", name, exc)
        return None


# ── Video endpoints ────────────────────────────────────────────

@router.post(
    "/video/{project_id}/init",
    response_model=UploadInitResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Initialize a video chunked-upload session",
)
def init_video_upload(project_id: str, body: UploadInitRequest, db: DBSession):
    return _init(db, project_id, body, "video")


@router.post(
    "/video/{project_id}/chunk",
    response_model=ChunkResponse,
    summary="Upload a single video chunk",
)
async def upload_video_chunk(
    project_id: str,
    upload_id: str = Form(...),
    chunk_index: int = Form(..., ge=0),
    chunk: UploadFile = File(...),
    db: DBSession = None,
):
    return await _chunk(upload_id, chunk_index, chunk)


@router.post(
    "/video/{project_id}/complete",
    response_model=UploadCompleteResponse,
    summary="Assemble video chunks and queue FFmpeg metadata extraction",
)
def complete_video_upload(
    project_id: str,
    body: CompleteUploadRequest,
    db: DBSession,
):
    assembled = _complete(body)
    resolved = ensure_project(db, assembled.get("project_id") or project_id)

    video = Video(
        project_id=resolved,
        filename=assembled["filename"],
        original_filename=assembled.get("original_filename") or assembled["filename"],
        file_path=assembled["file_path"],
        file_size=assembled["file_size"],
        mime_type=assembled.get("mime_type"),
        status=VideoStatus.PROCESSING,
    )
    db.add(video)
    db.commit()
    db.refresh(video)

    task_id = _enqueue(
        extract_media_metadata,
        file_path=assembled["file_path"],
        video_id=str(video.id),
        generate_thumbnail=True,
    )

    return UploadCompleteResponse(
        upload_id=assembled["upload_id"],
        filename=assembled["filename"],
        file_size=assembled["file_size"],
        file_path=assembled["file_path"],
        media_type=assembled["media_type"],
        video_id=str(video.id),
        task_id=task_id,
        status="processing" if task_id else "uploaded",
    )


# ── Audio endpoints ────────────────────────────────────────────

@router.post(
    "/music/{project_id}/init",
    response_model=UploadInitResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Initialize an audio chunked-upload session",
)
def init_music_upload(project_id: str, body: UploadInitRequest, db: DBSession):
    return _init(db, project_id, body, "audio")


@router.post(
    "/music/{project_id}/chunk",
    response_model=ChunkResponse,
    summary="Upload a single audio chunk",
)
async def upload_music_chunk(
    project_id: str,
    upload_id: str = Form(...),
    chunk_index: int = Form(..., ge=0),
    chunk: UploadFile = File(...),
    db: DBSession = None,
):
    return await _chunk(upload_id, chunk_index, chunk)


@router.post(
    "/music/{project_id}/complete",
    response_model=UploadCompleteResponse,
    summary="Assemble audio chunks and queue Librosa beat detection",
)
def complete_music_upload(
    project_id: str,
    body: CompleteUploadRequest,
    db: DBSession,
):
    assembled = _complete(body)
    resolved = ensure_project(db, assembled.get("project_id") or project_id)

    music = Music(
        project_id=resolved,
        filename=assembled["filename"],
        original_filename=assembled.get("original_filename") or assembled["filename"],
        file_path=assembled["file_path"],
        file_size=assembled["file_size"],
        mime_type=assembled.get("mime_type"),
        status=MusicStatus.ANALYZING,
    )
    db.add(music)
    db.commit()
    db.refresh(music)

    task_id = _enqueue(
        detect_beats_async,
        file_path=assembled["file_path"],
        music_id=str(music.id),
    )

    return UploadCompleteResponse(
        upload_id=assembled["upload_id"],
        filename=assembled["filename"],
        file_size=assembled["file_size"],
        file_path=assembled["file_path"],
        media_type=assembled["media_type"],
        music_id=str(music.id),
        task_id=task_id,
        status="analyzing" if task_id else "uploaded",
    )


# ── Status & Cancel ────────────────────────────────────────────

@router.get(
    "/status/{upload_id}",
    response_model=UploadStatusResponse,
    summary="Get the current progress of an upload session",
)
def get_upload_status(upload_id: str):
    result = upload_service.get_status(upload_id)
    return UploadStatusResponse(**result)


@router.delete(
    "/{upload_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Cancel an upload and delete all temp files",
)
def cancel_upload(upload_id: str):
    upload_service.cancel_session(upload_id)
