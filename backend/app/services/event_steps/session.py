"""Persist guided event-step sessions as JSON next to uploads."""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID

from app.core.config import settings
from app.services.event_steps.catalog import get_event


def _session_path(project_id: str | UUID) -> Path:
    root = Path(settings.upload_dir) / "event_sessions"
    root.mkdir(parents=True, exist_ok=True)
    return root / f"{project_id}.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _blank_step(step_meta: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": step_meta["id"],
        "index": step_meta["index"],
        "title": step_meta["title"],
        "hint": step_meta.get("hint") or "",
        "status": "locked",  # locked | ready | generating | preview | approved
        "video_id": None,
        "music_id": None,
        "video_path": None,
        "music_path": None,
        # Multiple source clips for one step (Decision Engine picks across all)
        "videos": [],  # [{id, path, name?}, ...]
        "style_id": None,
        "output_path": None,
        "output_url": None,
        "error": None,
        "approved_at": None,
        "updated_at": None,
    }


def create_session(
    project_id: str | UUID,
    *,
    event_type: str,
    style_id: Optional[str] = None,
) -> Dict[str, Any]:
    event = get_event(event_type)
    steps = [_blank_step(s) for s in event["steps"]]
    if steps:
        steps[0]["status"] = "ready"
        steps[0]["style_id"] = style_id or event["default_style"]
    session = {
        "project_id": str(project_id),
        "event_type": event["id"],
        "event_label": event["label"],
        "style_id": style_id or event["default_style"],
        "current_step_index": 0,
        "steps": steps,
        "final_status": "pending",  # pending | generating | ready | failed
        "final_output_path": None,
        "final_output_url": None,
        "created_at": _now(),
        "updated_at": _now(),
    }
    save_session(session)
    return session


def _media_exists(path_str: Optional[str]) -> bool:
    if not path_str:
        return False
    raw = Path(path_str)
    if raw.is_file():
        return True
    upload_root = Path(settings.upload_dir).resolve()
    candidates = [Path.cwd() / raw, upload_root / raw]
    parts = raw.parts
    if parts and parts[0].lower() == "uploads":
        candidates.append(upload_root / Path(*parts[1:]))
        candidates.append(upload_root.parent / raw)
    return any(c.is_file() for c in candidates)


def _probe_video_ok(path_str: Optional[str]) -> bool:
    """True only if file exists and has a decodable video stream (not a torn MP4)."""
    if not _media_exists(path_str):
        return False
    raw = Path(path_str)
    candidates = [raw, Path.cwd() / raw]
    upload_root = Path(settings.upload_dir).resolve()
    parts = raw.parts
    if parts and parts[0].lower() == "uploads":
        candidates.append(upload_root / Path(*parts[1:]))
    path = next((c for c in candidates if c.is_file()), None)
    if path is None:
        return False
    try:
        import json
        import subprocess

        ffmpeg = getattr(settings, "ffmpeg_path", "ffmpeg") or "ffmpeg"
        probe = Path(ffmpeg).with_name(
            "ffprobe.exe" if Path(ffmpeg).suffix.lower() == ".exe" else "ffprobe"
        )
        exe = str(probe) if probe.is_file() else "ffprobe"
        r = subprocess.run(
            [
                exe,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=codec_name,pix_fmt,nb_frames",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if r.returncode != 0:
            return False
        data = json.loads(r.stdout or "{}")
        streams = data.get("streams") or []
        if not streams:
            return False
        pix = (streams[0].get("pix_fmt") or "").lower()
        return pix not in ("", "unknown", "none")
    except Exception:
        return False


def _recover_stuck_steps(session: Dict[str, Any]) -> Dict[str, Any]:
    """If a crash left status=generating, promote only when a valid preview exists."""
    changed = False
    for step in session.get("steps") or []:
        if step.get("status") != "generating":
            continue
        if _probe_video_ok(step.get("output_path")):
            step["status"] = "preview"
            step["error"] = None
            changed = True
        else:
            step["status"] = "ready"
            step["output_path"] = None
            step["output_url"] = None
            step["error"] = step.get("error") or "Previous generate was interrupted — try again"
            changed = True
    if changed:
        return save_session(session)
    return session


def load_session(project_id: str | UUID) -> Optional[Dict[str, Any]]:
    path = _session_path(project_id)
    if not path.is_file():
        return None
    session = json.loads(path.read_text(encoding="utf-8"))
    return _recover_stuck_steps(session)


def save_session(session: Dict[str, Any]) -> Dict[str, Any]:
    session = deepcopy(session)
    session["updated_at"] = _now()
    path = _session_path(session["project_id"])
    path.write_text(json.dumps(session, indent=2), encoding="utf-8")
    return session


def get_or_create_session(
    project_id: str | UUID,
    *,
    event_type: Optional[str] = None,
    style_id: Optional[str] = None,
) -> Dict[str, Any]:
    existing = load_session(project_id)
    if existing and (not event_type or existing.get("event_type") == get_event(event_type)["id"]):
        return existing
    if not event_type:
        raise ValueError("event_type is required to create a new session")
    return create_session(project_id, event_type=event_type, style_id=style_id)


def current_step(session: Dict[str, Any]) -> Dict[str, Any]:
    idx = int(session.get("current_step_index") or 0)
    steps: List[Dict[str, Any]] = session.get("steps") or []
    if idx < 0 or idx >= len(steps):
        raise ValueError("current_step_index out of range")
    return steps[idx]


def update_step_media(
    session: Dict[str, Any],
    step_id: str,
    *,
    video_id: Optional[str] = None,
    music_id: Optional[str] = None,
    video_path: Optional[str] = None,
    music_path: Optional[str] = None,
    style_id: Optional[str] = None,
    videos: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    for step in session["steps"]:
        if step["id"] != step_id:
            continue
        if step["status"] == "locked":
            raise PermissionError("This step is locked — approve the previous step first")

        if videos is not None:
            cleaned: List[Dict[str, Any]] = []
            for row in videos:
                vid = str(row.get("id") or row.get("video_id") or "")
                path = row.get("path") or row.get("video_path")
                if not vid or not path:
                    continue
                cleaned.append(
                    {
                        "id": vid,
                        "path": path,
                        "name": row.get("name") or Path(str(path)).name,
                    }
                )
            step["videos"] = cleaned
            if cleaned:
                step["video_id"] = cleaned[0]["id"]
                step["video_path"] = cleaned[0]["path"]
            else:
                step["video_id"] = None
                step["video_path"] = None
        else:
            if video_id is not None:
                step["video_id"] = video_id
            if video_path is not None:
                step["video_path"] = video_path
            # Keep videos[] in sync when only a single video is bound (legacy clients)
            if video_id is not None or video_path is not None:
                if step.get("video_id") and step.get("video_path"):
                    step["videos"] = [
                        {
                            "id": str(step["video_id"]),
                            "path": step["video_path"],
                            "name": Path(str(step["video_path"])).name,
                        }
                    ]

        if music_id is not None:
            step["music_id"] = music_id
        if music_path is not None:
            step["music_path"] = music_path
        if style_id is not None:
            step["style_id"] = style_id
        step["updated_at"] = _now()
        if step["status"] in ("preview", "approved"):
            # New media invalidates previous preview until regenerated
            if videos is not None or video_id or music_id or video_path or music_path:
                step["status"] = "ready"
                step["output_path"] = None
                step["output_url"] = None
                step["approved_at"] = None
        return save_session(session)
    raise KeyError(f"Step not found: {step_id}")


def step_video_sources(step: Dict[str, Any]) -> List[Dict[str, str]]:
    """Return ordered video sources for a step (multi-clip aware, legacy-safe)."""
    rows = list(step.get("videos") or [])
    out: List[Dict[str, str]] = []
    seen: set[str] = set()
    for row in rows:
        vid = str(row.get("id") or "")
        path = row.get("path")
        if not vid or not path or vid in seen:
            continue
        seen.add(vid)
        out.append({"id": vid, "path": str(path), "name": str(row.get("name") or Path(str(path)).name)})
    if not out and step.get("video_id") and step.get("video_path"):
        out.append(
            {
                "id": str(step["video_id"]),
                "path": str(step["video_path"]),
                "name": Path(str(step["video_path"])).name,
            }
        )
    return out


def mark_step_generating(session: Dict[str, Any], step_id: str) -> Dict[str, Any]:
    for step in session["steps"]:
        if step["id"] == step_id:
            if step["status"] == "locked":
                raise PermissionError("Step is locked")
            # Drop stale preview so browsers / recovery never serve a mid-write file
            old = step.get("output_path")
            step["status"] = "generating"
            step["output_path"] = None
            step["output_url"] = None
            step["error"] = None
            step["updated_at"] = _now()
            saved = save_session(session)
            if old:
                try:
                    p = Path(old)
                    if p.is_file():
                        p.unlink(missing_ok=True)
                except OSError:
                    pass
            return saved
    raise KeyError(step_id)


def mark_step_preview(
    session: Dict[str, Any],
    step_id: str,
    *,
    output_path: str,
    output_url: str,
) -> Dict[str, Any]:
    for step in session["steps"]:
        if step["id"] == step_id:
            step["status"] = "preview"
            step["output_path"] = output_path
            step["output_url"] = output_url
            step["error"] = None
            step["updated_at"] = _now()
            return save_session(session)
    raise KeyError(step_id)


def mark_step_failed(session: Dict[str, Any], step_id: str, error: str) -> Dict[str, Any]:
    for step in session["steps"]:
        if step["id"] == step_id:
            step["status"] = "ready"
            step["error"] = error
            step["updated_at"] = _now()
            return save_session(session)
    raise KeyError(step_id)


def approve_step(session: Dict[str, Any], step_id: str) -> Dict[str, Any]:
    steps = session["steps"]
    for i, step in enumerate(steps):
        if step["id"] != step_id:
            continue
        if step["status"] != "preview":
            raise PermissionError("Generate a preview before approving this step")
        if not step.get("output_path"):
            raise PermissionError("No rendered output to approve")
        step["status"] = "approved"
        step["approved_at"] = _now()
        step["updated_at"] = _now()
        # Unlock next step only
        if i + 1 < len(steps):
            nxt = steps[i + 1]
            if nxt["status"] == "locked":
                nxt["status"] = "ready"
                nxt["style_id"] = nxt.get("style_id") or session.get("style_id")
            session["current_step_index"] = i + 1
        else:
            session["current_step_index"] = i
        return save_session(session)
    raise KeyError(step_id)


def all_steps_approved(session: Dict[str, Any]) -> bool:
    return all(s.get("status") == "approved" for s in session.get("steps") or [])
