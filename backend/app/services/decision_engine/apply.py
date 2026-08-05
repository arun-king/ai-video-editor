"""
Map Decision Engine plans → timeline JSON + RenderClips.

Creative intent must already live on the plan. These helpers only translate
tokens for persistence and FFmpeg execution — they never invent edits.

Unified flow: Analysis → Story Planner → Decision Engine → TimelinePlan → Renderer
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from app.services.decision_engine.models import ClipEditDecision, EditingPlan
from app.services.decision_engine.timeline_plan.models import ColorGradeSpec, TimelinePlan
from app.services.render.engine import RenderClip


# Decision-engine transition names → render transition tokens
_TRANSITION_MAP = {
    "none": "cut",
    "hard_cut": "cut",
    "soft_cut": "cut",
    "flash_cut": "cut",
    "whip_pan": "cut",
    "crossfade": "dissolve",
    "dissolve": "dissolve",
    "fade_to_black": "fadeblack",
}

# Animation FX the FFmpeg layer currently executes well (capability filter)
_ANIM_FX = {
    "shake",
    "blur_ramp",
    "zoom_blur",
    "flash_white",
    "flash_warm",
    "soft_glow",
    "light_leak",
    "vignette_soft",
    "dreamy",
    "warm_bloom",
    "film_grain_clip",
}

# Decision Engine look tokens → numeric grade dict for the renderer
_LOOK_GRADE: Dict[str, Dict[str, Any]] = {
    "warm": {
        "contrast": 1.05,
        "brightness": 0.02,
        "saturation": 1.08,
        "gamma": 1.02,
        "rs": 0.07,
        "gs": 0.02,
        "bs": -0.04,
        "vignette": True,
        "warm_tint": True,
    },
    "golden": {
        "contrast": 1.06,
        "brightness": 0.03,
        "saturation": 1.12,
        "gamma": 1.04,
        "rs": 0.10,
        "gs": 0.04,
        "bs": -0.06,
        "vignette": True,
        "warm_tint": True,
    },
    "cinematic": {
        "contrast": 1.15,
        "brightness": -0.02,
        "saturation": 0.95,
        "gamma": 0.95,
        "rs": 0.04,
        "gs": 0.0,
        "bs": -0.05,
        "vignette": True,
        "warm_tint": False,
    },
    "natural": {
        "contrast": 1.02,
        "brightness": 0.0,
        "saturation": 1.0,
        "gamma": 1.0,
        "rs": 0.0,
        "gs": 0.0,
        "bs": 0.0,
        "vignette": False,
        "warm_tint": False,
    },
    "moody": {
        "contrast": 1.18,
        "brightness": -0.04,
        "saturation": 0.88,
        "gamma": 0.92,
        "rs": -0.02,
        "gs": 0.0,
        "bs": 0.06,
        "vignette": True,
        "warm_tint": False,
    },
}


def map_transition(name: str) -> str:
    key = (name or "hard_cut").strip().lower()
    return _TRANSITION_MAP.get(key, "cut")


def map_effects(effects: Sequence[str], *, motion_only: bool = True) -> List[str]:
    """Translate plan effect tokens to renderable FX names (capability filter only)."""
    out: List[str] = []
    for raw in effects or []:
        fx = str(raw or "").strip().lower()
        if fx in ("", "none", "slow_mo"):
            continue
        if motion_only and fx not in _ANIM_FX:
            continue
        if fx not in out:
            out.append(fx)
    return out


def grade_spec_to_render_dict(grade: Optional[ColorGradeSpec]) -> Optional[Dict[str, Any]]:
    """Map TimelinePlan ColorGradeSpec tokens → renderer grade dict (or None)."""
    if grade is None:
        return None
    look = str(grade.look or "none").strip().lower()
    if look in ("", "none") or float(grade.strength or 0.0) <= 0.05:
        return None
    base = _LOOK_GRADE.get(look)
    if not base:
        return None
    s = max(0.0, min(1.0, float(grade.strength or 0.0)))
    out = dict(base)
    out["saturation"] = 1.0 + (float(base.get("saturation", 1.0)) - 1.0) * s
    out["rs"] = float(base.get("rs", 0.0)) * s
    out["gs"] = float(base.get("gs", 0.0)) * s
    out["bs"] = float(base.get("bs", 0.0)) * s
    return out


def timeline_plan_to_render_clips(
    plan: TimelinePlan,
    video_paths: Dict[str, str],
    *,
    default_video_id: Optional[str] = None,
    force_hard_cuts: bool = False,
    motion_only_fx: bool = True,
) -> List[RenderClip]:
    """
    Map ``TimelinePlan`` → RenderClips.

    Faithful translation of Decision Engine tokens. Does not pick transitions,
    motions, or effects — those must already be on the plan.
    """
    out: List[RenderClip] = []
    for clip in plan.clips:
        path = video_paths.get(clip.video_id)
        if not path and default_video_id:
            path = video_paths.get(default_video_id)
        if not path:
            raise KeyError(f"No media path for video_id={clip.video_id}")

        transition = "cut" if force_hard_cuts else map_transition(clip.transition.name)
        tdur = 0.0 if transition == "cut" else float(clip.transition.duration_sec or 0.0)
        motion = clip.camera_motion.motion
        if motion in ("", "none"):
            motion = "hold"
        # Token translation: slow_mo effect → playback speed when plan left speed at 1.0
        speed = float(clip.speed or 1.0)
        fx_list = list(clip.effects or [])
        if speed >= 0.98 and any(str(x).lower() == "slow_mo" for x in fx_list):
            speed = 0.62
        intensity = float(clip.camera_motion.intensity or 1.0)
        if intensity <= 0:
            intensity = 1.0
        out.append(
            RenderClip(
                path=path,
                source_start=float(clip.source_start),
                source_end=float(clip.source_end),
                transition=transition,
                transition_duration=tdur,
                motion_effect=motion,
                motion_intensity=intensity,
                visual_effects=map_effects(fx_list, motion_only=motion_only_fx),
                playback_speed=speed,
                timeline_duration=float(clip.duration),
            )
        )
    return out


def timeline_plan_to_payload(
    plan: TimelinePlan,
    *,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Serialize TimelinePlan to a renderer-safe timeline JSON document."""
    clips: List[Dict[str, Any]] = []
    for clip in plan.clips:
        clips.append(
            {
                "id": clip.clip_id,
                "videoId": clip.video_id,
                "sourceStart": clip.source_start,
                "sourceEnd": clip.source_end,
                "start": clip.start_time,
                "end": clip.end_time,
                "duration": clip.duration,
                "storyPhase": clip.story_section,
                "musicSection": clip.music_section,
                "transition": map_transition(clip.transition.name),
                "transitionName": clip.transition.name,
                "transitionCategory": clip.transition.category,
                "transitionDuration": clip.transition.duration_sec,
                "motionEffect": clip.camera_motion.motion,
                "motionIntensity": clip.camera_motion.intensity,
                "visualEffects": list(clip.effects),
                "playbackSpeed": clip.speed,
                "colorGrade": clip.color_grade.model_dump(mode="json"),
                "beatAlignment": clip.beat_alignment.model_dump(mode="json"),
                "confidenceScore": clip.confidence_score,
                "beatStart": clip.beat_alignment.beat_start,
                "beatEnd": clip.beat_alignment.beat_end,
                "beatStrength": clip.beat_alignment.beat_strength,
            }
        )
    return {
        "version": plan.version,
        "schema": "timeline_plan.v1",
        "planId": plan.plan_id,
        "styleId": plan.style_id,
        "profileId": plan.profile_id,
        "musicStart": plan.music_start,
        "duration": plan.duration,
        "grade": plan.color_grade.model_dump(mode="json"),
        "clips": clips,
        "metadata": {
            **(metadata or {}),
            **(plan.meta or {}),
            "engine": (plan.meta or {}).get("engine", "decision_engine_orchestrator_v1"),
        },
    }


def save_timeline_plan_artifacts(
    plan: TimelinePlan,
    *,
    timeline_path: Path,
    trace_path: Optional[Path] = None,
    critic_path: Optional[Path] = None,
    decision_trace: Optional[List[Dict[str, Any]]] = None,
    critic_report: Optional[Any] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Persist TimelinePlan (+ optional trace/critic) to disk."""
    payload = timeline_plan_to_payload(plan, metadata=metadata)
    timeline_path.parent.mkdir(parents=True, exist_ok=True)
    timeline_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    plan_path = timeline_path.with_name(
        timeline_path.name.replace("_timeline.json", "_timeline_plan.json")
    )
    if plan_path == timeline_path:
        plan_path = timeline_path.with_suffix(".plan.json")
    plan_path.write_text(plan.to_json(indent=2), encoding="utf-8")

    if trace_path is None:
        trace_path = timeline_path.with_name(
            timeline_path.stem.replace("_timeline", "") + "_decision_trace.json"
        )
    trace_doc = {
        "style_id": plan.style_id,
        "profile_id": plan.profile_id,
        "plan_id": plan.plan_id,
        "meta": plan.meta,
        "trace": list(decision_trace or []),
    }
    trace_path.write_text(json.dumps(trace_doc, indent=2), encoding="utf-8")

    if critic_report is not None:
        if critic_path is None:
            critic_path = timeline_path.with_name(
                timeline_path.stem.replace("_timeline", "") + "_critic.json"
            )
        payload_critic = (
            critic_report.to_dict()
            if hasattr(critic_report, "to_dict")
            else critic_report
        )
        critic_path.write_text(json.dumps(payload_critic, indent=2), encoding="utf-8")

    return payload


# ── Legacy EditingPlan helpers (backward compatibility) ─────────


def plan_to_timeline_payload(
    plan: EditingPlan,
    *,
    video_id: str,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    clips: List[Dict[str, Any]] = []
    for d in plan.clips:
        clips.append(_decision_to_clip_json(d, video_id=video_id))

    return {
        "version": 1,
        "styleId": plan.style_id,
        "profileId": plan.profile_id,
        "musicStart": plan.music_start,
        "duration": plan.total_duration,
        "grade": {
            "look": plan.grade.look,
            "strength": plan.grade.strength,
            "scope": plan.grade.scope,
        },
        "story": {
            "phases": [
                {
                    "id": p.id,
                    "label": p.label,
                    "targetSec": p.target_sec,
                    "clipIds": list(p.clip_ids),
                }
                for p in plan.story.phases
            ]
        },
        "clips": clips,
        "metadata": {
            **(metadata or {}),
            "engine": plan.meta.get("engine", "decision_engine_v1"),
            "seed": plan.meta.get("seed"),
        },
    }


def plan_to_render_clips(
    plan: EditingPlan,
    video_paths: Dict[str, str],
    *,
    default_video_id: str,
    force_hard_cuts: bool = False,
    motion_only_fx: bool = True,
) -> List[RenderClip]:
    """Legacy EditingPlan → RenderClips. No creative invention."""
    out: List[RenderClip] = []
    for d in plan.clips:
        path = video_paths.get(d.video_id) or video_paths.get(default_video_id)
        if not path:
            raise KeyError(f"No media path for video_id={d.video_id}")
        transition = "cut" if force_hard_cuts else map_transition(d.transition.name)
        tdur = 0.0 if transition == "cut" else float(d.transition.duration_sec or 0.0)
        motion = d.motion.motion if d.motion.motion not in ("", "none") else "hold"
        intensity = float(d.motion.intensity or 1.0) or 1.0
        out.append(
            RenderClip(
                path=path,
                source_start=d.source_start,
                source_end=d.source_end,
                transition=transition,
                transition_duration=tdur,
                motion_effect=motion,
                motion_intensity=intensity,
                visual_effects=map_effects(d.effects.effects, motion_only=motion_only_fx),
                playback_speed=float(d.playback_speed or 1.0),
                timeline_duration=d.timeline_duration,
            )
        )
    return out


def save_plan_artifacts(
    plan: EditingPlan,
    *,
    timeline_path: Path,
    trace_path: Optional[Path] = None,
    video_id: str,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    payload = plan_to_timeline_payload(plan, video_id=video_id, metadata=metadata)
    timeline_path.parent.mkdir(parents=True, exist_ok=True)
    timeline_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if trace_path is None:
        trace_path = timeline_path.with_name(
            timeline_path.stem.replace("_timeline", "") + "_decision_trace.json"
        )
        if trace_path == timeline_path:
            trace_path = timeline_path.with_name(timeline_path.stem + "_decision_trace.json")
    trace_doc = {
        "style_id": plan.style_id,
        "profile_id": plan.profile_id,
        "meta": plan.meta,
        "grade": {
            "look": plan.grade.look,
            "strength": plan.grade.strength,
            "scope": plan.grade.scope,
            "reasons": plan.grade.reasons,
        },
        "trace": plan.decision_trace,
    }
    trace_path.write_text(json.dumps(trace_doc, indent=2), encoding="utf-8")
    return payload


def _decision_to_clip_json(d: ClipEditDecision, *, video_id: str) -> Dict[str, Any]:
    return {
        "id": d.clip_id,
        "videoId": d.video_id or video_id,
        "sourceStart": d.source_start,
        "sourceEnd": d.source_end,
        "start": d.timeline_start,
        "end": d.timeline_end,
        "duration": d.timeline_duration,
        "storyPhase": d.story_phase,
        "transition": map_transition(d.transition.name),
        "transitionDuration": d.transition.duration_sec,
        "motionEffect": d.motion.motion,
        "motionIntensity": d.motion.intensity,
        "visualEffects": list(d.effects.effects),
        "playbackSpeed": d.playback_speed,
        "decisionReasons": list(d.reasons),
    }
