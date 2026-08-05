"""Upload service — manages chunked upload sessions on disk."""

import json
import math
import shutil
from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import HTTPException, UploadFile

from app.core.config import settings


# ── Helpers ────────────────────────────────────────────────────

def _temp_dir(upload_id: str) -> Path:
    return Path(settings.upload_dir) / "temp" / upload_id


def _meta_path(upload_id: str) -> Path:
    return _temp_dir(upload_id) / "meta.json"


def _read_meta(upload_id: str) -> dict:
    path = _meta_path(upload_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Upload session not found: {upload_id}")
    return json.loads(path.read_text(encoding="utf-8"))


def _write_meta(upload_id: str, meta: dict) -> None:
    _meta_path(upload_id).write_text(json.dumps(meta), encoding="utf-8")


# ── Public API ─────────────────────────────────────────────────

def init_session(
    *,
    project_id: str,
    filename: str,
    file_size: int,
    mime_type: str,
    chunk_size: int,
    media_type: str,  # "video" | "audio"
) -> dict:
    """
    Create a new upload session.
    Returns meta dict with upload_id and total_chunks.
    """
    upload_id = str(uuid4())
    total_chunks = math.ceil(file_size / chunk_size)

    temp_dir = _temp_dir(upload_id)
    temp_dir.mkdir(parents=True, exist_ok=True)

    meta = {
        "upload_id": upload_id,
        "project_id": str(project_id),
        "filename": filename,
        "file_size": file_size,
        "mime_type": mime_type,
        "chunk_size": chunk_size,
        "total_chunks": total_chunks,
        "received_chunks": [],
        "media_type": media_type,
    }
    _write_meta(upload_id, meta)

    return {
        "upload_id": upload_id,
        "total_chunks": total_chunks,
        "chunk_size": chunk_size,
    }


async def save_chunk(upload_id: str, chunk_index: int, chunk: UploadFile) -> dict:
    """
    Write one chunk to disk and update the session metadata.
    Returns updated chunk counts.
    """
    meta = _read_meta(upload_id)
    temp_dir = _temp_dir(upload_id)

    # Validate chunk index
    if chunk_index < 0 or chunk_index >= meta["total_chunks"]:
        raise HTTPException(
            status_code=400,
            detail=f"chunk_index {chunk_index} out of range (0–{meta['total_chunks'] - 1})",
        )

    # Write chunk bytes
    chunk_path = temp_dir / f"chunk_{chunk_index:06d}"
    content = await chunk.read()
    chunk_path.write_bytes(content)

    # Register chunk (idempotent — re-uploading a chunk is OK)
    if chunk_index not in meta["received_chunks"]:
        meta["received_chunks"].append(chunk_index)
    _write_meta(upload_id, meta)

    received = len(meta["received_chunks"])
    total = meta["total_chunks"]

    return {
        "upload_id": upload_id,
        "chunk_index": chunk_index,
        "received_chunks": received,
        "total_chunks": total,
        "is_complete": received == total,
    }


def assemble(upload_id: str) -> dict:
    """
    Concatenate all chunks into the final file.
    Cleans up the temp directory afterwards.
    Returns the final file path and metadata.
    """
    meta = _read_meta(upload_id)
    received = len(meta["received_chunks"])
    total = meta["total_chunks"]

    if received < total:
        raise HTTPException(
            status_code=400,
            detail=f"Incomplete upload: {received}/{total} chunks received.",
        )

    media_type = meta["media_type"]  # "video" | "audio"
    project_id = meta["project_id"]

    # Destination directory
    final_dir = (
        Path(settings.upload_dir) / f"{media_type}s" / project_id
    )
    final_dir.mkdir(parents=True, exist_ok=True)

    # Resolve filename collision
    safe_name = Path(meta["filename"]).name
    final_path = final_dir / safe_name
    counter = 1
    while final_path.exists():
        stem = Path(safe_name).stem
        suffix = Path(safe_name).suffix
        final_path = final_dir / f"{stem}_{counter}{suffix}"
        counter += 1

    # Stream-concatenate chunks
    temp_dir = _temp_dir(upload_id)
    with open(final_path, "wb") as out:
        for i in range(total):
            chunk_path = temp_dir / f"chunk_{i:06d}"
            if not chunk_path.exists():
                raise HTTPException(
                    status_code=500,
                    detail=f"Chunk file missing: chunk_{i:06d}",
                )
            out.write(chunk_path.read_bytes())

    # Cleanup
    shutil.rmtree(temp_dir, ignore_errors=True)

    return {
        "upload_id": upload_id,
        "filename": final_path.name,
        "original_filename": meta["filename"],
        "file_size": meta["file_size"],
        "file_path": str(final_path),
        "media_type": media_type,
        "mime_type": meta.get("mime_type"),
        "project_id": project_id,
    }


def cancel_session(upload_id: str) -> None:
    """Delete all temp files for an upload session."""
    temp_dir = _temp_dir(upload_id)
    if temp_dir.exists():
        shutil.rmtree(temp_dir, ignore_errors=True)


def get_status(upload_id: str) -> dict:
    """Return the current progress of an upload session."""
    meta = _read_meta(upload_id)
    received = len(meta["received_chunks"])
    total = meta["total_chunks"]
    return {
        "upload_id": upload_id,
        "filename": meta["filename"],
        "received_chunks": received,
        "total_chunks": total,
        "is_complete": received == total,
        "percentage": round((received / total) * 100, 1) if total > 0 else 0.0,
    }
