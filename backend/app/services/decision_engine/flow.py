"""
Unified Decision Flow — canonical creative pipeline.

Target architecture
-------------------
Analysis → Story Planner → Decision Engine → TimelinePlan → Renderer

This module is the single entry point for new callers. Creative decisions
(transition, motion, effects, speed, grade, duration, clip choice) are made
only inside ``DecisionOrchestrator``. The renderer must execute the resulting
``TimelinePlan`` without inventing edits.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence
from uuid import UUID

from app.services.decision_engine.apply import (
    grade_spec_to_render_dict,
    timeline_plan_to_render_clips,
)
from app.services.decision_engine.orchestrator import DecisionOrchestrator, OrchestratorResult
from app.services.decision_engine.timeline_plan.models import TimelinePlan
from app.services.render.engine import RenderClip, RenderOptions
from app.services.timeline.models import Beat, Scene


def run_decision_flow(
    *,
    style_id: str,
    scenes: Sequence[Scene],
    beats: Sequence[Beat] | None = None,
    music_duration: float,
    music_start: float = 0.0,
    bpm: float = 100.0,
    seed: Optional[int] = None,
    apply_grade: bool = True,
    project_id: Optional[str | UUID] = None,
) -> OrchestratorResult:
    """
    Run the unified creative pipeline.

    Analysis inputs (scenes + beats) → Story Planning → Candidate Generation
    → Scoring → Anti-Repetition → Timeline Builder → Editor Critic → TimelinePlan.
    """
    return DecisionOrchestrator().plan_from_scenes(
        style_id=style_id,
        scenes=scenes,
        beats=beats,
        music_duration=music_duration,
        music_start=music_start,
        bpm=bpm,
        seed=seed,
        apply_grade=apply_grade,
        project_id=str(project_id) if project_id is not None else None,
    )


def timeline_plan_to_execution_clips(
    plan: TimelinePlan,
    video_paths: Dict[str, str],
    *,
    default_video_id: Optional[str] = None,
) -> List[RenderClip]:
    """
    Faithful TimelinePlan → RenderClip translation for the renderer.

    Defaults keep Decision Engine transitions/effects (no hard-cut override,
    no creative invention).
    """
    return timeline_plan_to_render_clips(
        plan,
        video_paths,
        default_video_id=default_video_id,
        force_hard_cuts=False,
        motion_only_fx=True,  # execution capability whitelist, not a creative pick
    )


def execution_render_options(
    plan: TimelinePlan,
    *,
    music_path: Optional[str] = None,
    resolution: str = "1080p",
    fps: int = 24,
    music_volume: float = 0.95,
    fade_in: float = 0.2,
    fade_out: float = 0.3,
    aspect_ratio: str = "16:9",
    prefer_gpu: bool = False,
) -> RenderOptions:
    """
    Build RenderOptions that execute the plan — no StylePreset creative overrides.

    Per-clip transition / motion / FX / speed come from RenderClips derived from
    TimelinePlan. Global options here are technical (resolution, music path, fades).
    Timeline-level color grade is taken from the plan when present.
    """
    grade = grade_spec_to_render_dict(plan.color_grade)
    return RenderOptions(
        resolution=resolution,
        fps=int(fps),
        fade_in=float(fade_in),
        fade_out=float(fade_out),
        music_path=music_path,
        music_volume=float(music_volume),
        music_start=float(plan.music_start or 0.0),
        prefer_gpu=prefer_gpu,
        # Inert globals — per-clip decisions already live on RenderClip
        transition_type="cut",
        motion_effect="hold",
        color_grade=grade,
        crossfade_duration=0.0,
        aspect_ratio=aspect_ratio,
    )


def decision_flow_summary(result: OrchestratorResult) -> Dict[str, Any]:
    """Small debug/meta summary of a unified flow run (non-creative)."""
    plan = result.timeline_plan
    return {
        "style_id": plan.style_id,
        "profile_id": plan.profile_id,
        "clip_count": plan.clip_count,
        "duration": plan.duration,
        "seed": (result.meta or {}).get("seed"),
        "quality_score": getattr(result.critic_report, "quality_score", None),
        "engine": "decision_flow_v1",
    }
