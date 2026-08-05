"""Shared filesystem helpers — resolve upload paths regardless of process cwd."""

from __future__ import annotations

from pathlib import Path

from app.core.config import settings

# backend/app/utils/paths.py → parents[2] = backend/
BACKEND_ROOT = Path(__file__).resolve().parents[2]


def upload_root() -> Path:
    """Absolute uploads directory (always under the backend package)."""
    configured = Path(settings.upload_dir)
    if configured.is_absolute():
        return configured.resolve()
    return (BACKEND_ROOT / configured).resolve()


def resolve_upload_path(file_path: str | Path) -> Path | None:
    """
    Try several locations for a stored media path and return the first existing file.
    Returns None if nothing matches.
    """
    raw = Path(str(file_path).replace("\\", "/"))
    root = upload_root()
    candidates: list[Path] = []

    if raw.is_absolute():
        candidates.append(raw)
    else:
        parts = raw.parts
        # Stored as uploads/audios/... or audios/...
        if parts and parts[0].lower() in {"uploads", "upload"}:
            rel = Path(*parts[1:]) if len(parts) > 1 else Path()
            candidates.append(root / rel)
            candidates.append(BACKEND_ROOT / raw)
            candidates.append(Path.cwd() / raw)
        else:
            candidates.append(root / raw)
            candidates.append(BACKEND_ROOT / "uploads" / raw)
            candidates.append(Path.cwd() / raw)
            candidates.append(Path.cwd() / "uploads" / raw)

    seen: set[Path] = set()
    for c in candidates:
        try:
            p = c.resolve()
        except OSError:
            continue
        if p in seen:
            continue
        seen.add(p)
        if p.is_file():
            return p
    return None
