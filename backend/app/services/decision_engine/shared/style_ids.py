"""Style id normalization shared by StyleProfile and StylePreset lookups."""

from __future__ import annotations

from typing import Dict, Optional

# Aliases safe for both get_profile and get_preset (same resolved id either way).
COMMON_STYLE_ALIASES: Dict[str, str] = {
    "luxury": "luxury_wedding",
    "reel": "instagram_reel",
    "cinema": "cinematic",
    "film": "cinematic",
}


def normalize_style_key(style_id: Optional[str], *, default: str = "") -> str:
    """Lowercase + unify spaces/dashes to underscores."""
    return (style_id or default).strip().lower().replace(" ", "_").replace("-", "_")
