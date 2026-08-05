"""Per-clip animation FX — motion helpers only (no color grading).

Color grades (warm/cool/teal/saturate/grain looks) are intentionally excluded.
Clips differ via camera motion + light animation FX (blur, shake, beat flash).
"""

from __future__ import annotations

from typing import List, Optional, Sequence


NONE = "none"
FLASH_WHITE = "flash_white"
SHAKE = "shake"
BLUR_RAMP = "blur_ramp"
ZOOM_BLUR = "zoom_blur"

# Animation-only cycle — adjacent clips get different motion accents
_ANIM_CYCLE = [
    NONE,
    BLUR_RAMP,
    SHAKE,
    ZOOM_BLUR,
    NONE,
    BLUR_RAMP,
    ZOOM_BLUR,
    SHAKE,
]

_STYLE_CYCLE: dict[str, List[str]] = {
    "romantic": [NONE, BLUR_RAMP, NONE, ZOOM_BLUR, NONE, BLUR_RAMP],
    "cinematic": list(_ANIM_CYCLE),
    "luxury_wedding": [NONE, BLUR_RAMP, NONE, ZOOM_BLUR, NONE, BLUR_RAMP],
    "traditional": [NONE, BLUR_RAMP, NONE, SHAKE, NONE],
    "instagram_reel": [SHAKE, BLUR_RAMP, ZOOM_BLUR, SHAKE, NONE, BLUR_RAMP, ZOOM_BLUR],
}


def pick_visual_effects(
    *,
    style_id: str,
    index: int,
    story_phase: str = "rising",
    beat_strength: float = 1.0,
    scene_type: str = "general",
    labels: Sequence[str] | None = None,
    previous: Optional[Sequence[str]] = None,
) -> List[str]:
    """
    Return 0–2 animation FX ids (no color grades).
    Strong beats get a short white flash so cuts feel on the music.
    """
    key = (style_id or "cinematic").strip().lower()
    cycle = list(_STYLE_CYCLE.get(key, _ANIM_CYCLE))
    prev = tuple(previous or ())
    prev_primary = prev[0] if prev else None

    primary = cycle[index % len(cycle)]
    if primary == prev_primary and len(cycle) > 1:
        primary = cycle[(index + 1) % len(cycle)]

    # Action scenes prefer shake / blur
    blob = " ".join(
        [scene_type or "", *[str(x).lower() for x in (labels or [])]]
    )
    if any(k in blob for k in ("danc", "party", "motion", "action", "crowd")):
        for cand in (SHAKE, ZOOM_BLUR, BLUR_RAMP):
            if cand != prev_primary:
                primary = cand
                break

    stack: List[str] = []

    # Beat flash — sync cue, not a color grade
    if beat_strength >= 1.4 and prev_primary != FLASH_WHITE:
        stack.append(FLASH_WHITE)

    if primary and primary != NONE and primary not in stack:
        stack.append(primary)

    # Climax: add shake if we only have flash/none
    if story_phase == "climax" and SHAKE not in stack and primary != SHAKE:
        if beat_strength >= 1.25 and (not stack or stack == [FLASH_WHITE]):
            stack.append(SHAKE)

    return stack[:2]
