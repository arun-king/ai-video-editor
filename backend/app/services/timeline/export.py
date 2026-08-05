"""Timeline export — timeline.json (+ helpers)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from app.services.timeline.models import TimelineConfig, TimelineSegment


def segments_to_dict(
    segments: Sequence[TimelineSegment],
    *,
    config: TimelineConfig | None = None,
    metadata: Optional[Dict[str, Any]] = None,
    style: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build the canonical timeline.json structure."""
    clips = []
    for i, seg in enumerate(segments):
        clips.append({
            "index": i,
            "sceneId": seg.scene_id,
            "videoId": seg.video_id,
            "sourceStart": seg.source_start,
            "sourceEnd": seg.source_end,
            "start": seg.timeline_start,
            "end": seg.timeline_end,
            "duration": round(seg.duration, 4),
            "beatStart": seg.beat_start,
            "beatEnd": seg.beat_end,
            "transition": seg.transition,
            "transitionDuration": round(getattr(seg, "transition_duration", 0.0) or 0.0, 4),
            "motionEffect": getattr(seg, "motion_effect", "hold") or "hold",
            "motionIntensity": round(getattr(seg, "motion_intensity", 1.0) or 1.0, 3),
            "visualEffects": list(getattr(seg, "visual_effects", None) or []),
            "beatStrength": round(getattr(seg, "beat_strength", 1.0) or 1.0, 4),
            "score": seg.score,
            "storyPhase": seg.story_phase,
            "labels": seg.labels,
        })

    total = clips[-1]["end"] if clips else 0.0
    cfg = config or TimelineConfig()
    settings: Dict[str, Any] = {
        "minClipDuration": cfg.min_clip_duration,
        "maxClipDuration": cfg.max_clip_duration,
        "preferredClipDuration": cfg.preferred_clip_duration,
        "forbidAdjacentDuplicate": cfg.forbid_adjacent_duplicate,
        "maxDurationJumpRatio": cfg.max_duration_jump_ratio,
        "weights": {
            "highlight": cfg.weight_highlight,
            "emotion": cfg.weight_emotion,
            "motion": cfg.weight_motion,
            "freshness": cfg.weight_freshness,
            "storyFit": cfg.weight_story_fit,
        },
    }
    if style:
        settings["style"] = style

    return {
        "version": 1,
        "duration": round(total, 4),
        "clipCount": len(clips),
        "clips": clips,
        "settings": settings,
        "metadata": metadata or {},
    }


def export_timeline_json(
    segments: Sequence[TimelineSegment],
    output_path: str | Path,
    *,
    config: TimelineConfig | None = None,
    metadata: Optional[Dict[str, Any]] = None,
    style: Optional[Dict[str, Any]] = None,
) -> Path:
    """Write timeline.json to disk; return the path."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = segments_to_dict(segments, config=config, metadata=metadata, style=style)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path
