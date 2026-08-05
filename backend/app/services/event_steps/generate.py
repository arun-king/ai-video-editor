"""Generate one event-step highlight from one or more video clips + one song."""

from __future__ import annotations

import logging
import secrets
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID

from app.core.config import settings
from app.services.beat_detection_service import detect_beats
from app.services.music_structure_service import (
    annotate_beats_with_structure,
    detect_music_structure,
)
from app.services.decision_engine.apply import save_timeline_plan_artifacts
from app.services.decision_engine.flow import (
    execution_render_options,
    run_decision_flow,
    timeline_plan_to_execution_clips,
)
from app.services.event_steps import session as step_session
from app.services.highlight_detection_service import (
    HighlightDetectionError,
    detect_highlights,
)
from app.services.person_tracking import save_person_graph, track_project_people_safe
from app.services.wedding_knowledge import apply_wedding_events_to_scenes_safe
from app.services.render.engine import render_timeline
from app.services.scene_detection_service import detect_scenes
from app.services.styles.presets import get_preset
from app.services.timeline.generator import scenes_from_highlights
from app.services.timeline.models import Beat, Scene

logger = logging.getLogger(__name__)


def _public_url(file_path: str) -> str:
    normalized = file_path.replace("\\", "/")
    idx = normalized.lower().find("uploads/")
    relative = normalized[idx:] if idx >= 0 else f"uploads/{normalized.lstrip('/')}"
    return "/" + relative.lstrip("/")


def _resolve_media_path(path_str: str) -> Path:
    """Resolve relative upload paths against cwd and settings.upload_dir."""
    raw = Path(path_str)
    if raw.is_file():
        return raw.resolve()
    upload_root = Path(settings.upload_dir).resolve()
    candidates = [
        Path.cwd() / raw,
        upload_root / raw,
    ]
    parts = raw.parts
    if parts and parts[0].lower() == "uploads":
        candidates.append(upload_root / Path(*parts[1:]))
        candidates.append(upload_root.parent / raw)
    for cand in candidates:
        if cand.is_file():
            return cand.resolve()
    return raw


def _scenes_from_detection(payload: dict, *, video_id: str) -> list[Scene]:
    scenes: list[Scene] = []
    for row in payload.get("scenes") or []:
        start = float(row.get("start_time", 0.0))
        end = float(row.get("end_time", 0.0))
        scenes.append(
            Scene(
                id=f"{video_id}:{row.get('index', len(scenes))}",
                start=start,
                end=end,
                duration=float(row.get("duration") or max(0.0, end - start)),
                highlight=0.55,
                motion=0.4,
                emotion=0.4,
                type="general",
                video_id=video_id,
            )
        )
    return scenes


def _beats_from_detection(
    timestamps: list,
    strengths: list,
    song_duration: float,
    *,
    sections: list | None = None,
) -> list[Beat]:
    """Build Beat list, preferring music-structure section timestamps when available."""
    if sections:
        return annotate_beats_with_structure(
            timestamps,
            strengths,
            sections,
            song_duration=song_duration,
        )
    # Fallback heuristic only when structure detection is unavailable
    beats: list[Beat] = []
    for i, ts in enumerate(timestamps):
        t = float(ts)
        strength = float(strengths[i]) if i < len(strengths) else 1.0
        section = "verse"
        if song_duration > 0:
            r = t / song_duration
            if r < 0.08:
                section = "intro"
            elif r < 0.28:
                section = "verse"
            elif r < 0.38:
                section = "pre-chorus"
            elif r < 0.55:
                section = "chorus"
            elif r < 0.68:
                section = "bridge"
            elif r < 0.82:
                section = "drop"
            else:
                section = "outro"
        beats.append(Beat(id=i, timestamp=t, strength=strength, section=section))
    return beats


def _collect_scenes_for_sources(
    sources: List[Dict[str, str]],
    *,
    song_duration: float,
) -> tuple[list[Scene], Dict[str, str], str]:
    """
    Scene-detect every clip, then enrich with existing Highlight Analysis.

    Highlight scores (faces / smiles / motion / dancing / camera / quality)
    feed Story Planning via Scene → ClipAnalysis. Falls back to unenriched
    scenes if highlight analysis fails for a clip.
    """
    all_scenes: list[Scene] = []
    video_paths: Dict[str, str] = {}
    default_video_id = sources[0]["id"]

    for src in sources:
        video_id = src["id"]
        resolved = _resolve_media_path(str(src["path"]))
        if not resolved.is_file():
            raise FileNotFoundError(f"Video not found: {src['path']}")
        video_paths[video_id] = str(resolved)

        scene_payload = detect_scenes(str(resolved), threshold=27.0, min_scene_len=0.5)
        raw_scenes = list(scene_payload.get("scenes") or [])
        scenes: list[Scene] = []

        if raw_scenes:
            try:
                highlight_payload = detect_highlights(
                    str(resolved),
                    scenes=raw_scenes,
                    top_n=max(10, len(raw_scenes)),
                    sample_fps=2.0,
                    threshold=27.0,
                    min_scene_len=0.5,
                )
                highlight_payload["video_id"] = video_id
                scenes = scenes_from_highlights(highlight_payload)
                logger.info(
                    "Highlight-enriched %s scenes for video_id=%s (overall=%.3f)",
                    len(scenes),
                    video_id,
                    float(highlight_payload.get("overall_score") or 0.0),
                )
            except HighlightDetectionError as exc:
                logger.warning(
                    "Highlight analysis unavailable for %s (%s) — using scene cuts only",
                    video_id,
                    exc,
                )
                scenes = _scenes_from_detection(scene_payload, video_id=video_id)
            except Exception as exc:  # noqa: BLE001 — keep generate resilient
                logger.warning(
                    "Highlight analysis failed for %s (%s) — using scene cuts only",
                    video_id,
                    exc,
                )
                scenes = _scenes_from_detection(scene_payload, video_id=video_id)

        if not scenes:
            dur = float(scene_payload.get("video_duration") or song_duration or 12.0)
            scenes = [
                Scene(
                    id=f"{video_id}:0",
                    start=0.0,
                    end=dur,
                    duration=dur,
                    highlight=0.6,
                    motion=0.4,
                    emotion=0.4,
                    type="general",
                    video_id=video_id,
                    visual_quality=0.6,
                )
            ]
        all_scenes.extend(scenes)

    return all_scenes, video_paths, default_video_id


def generate_step_render(
    project_id: str | UUID,
    step_id: str,
    *,
    style_id: Optional[str] = None,
    resolution: str = "1080p",
) -> Dict[str, Any]:
    """
    Sync generate for one step. Uses that step's video clip(s) + music.

    Multiple clips are pooled as scene candidates; the Decision Engine
    picks and orders them to sync with the uploaded song.

    Each call uses a fresh random seed so Regenerate produces a new cut.
    """
    session = step_session.load_session(project_id)
    if not session:
        raise ValueError("No event session — start an event wizard first")

    step = None
    for s in session["steps"]:
        if s["id"] == step_id:
            step = s
            break
    if step is None:
        raise KeyError(f"Unknown step: {step_id}")
    if step["status"] == "locked":
        raise PermissionError("Approve the previous step before generating this one")

    sources = step_session.step_video_sources(step)
    if not sources or not step.get("music_path"):
        raise ValueError("Upload one or more video clips and one song for this step first")

    music_path = _resolve_media_path(str(step["music_path"]))
    if not music_path.is_file():
        raise FileNotFoundError(f"Music not found: {step['music_path']}")

    style_key = style_id or step.get("style_id") or session.get("style_id") or "cinematic"
    try:
        preset = get_preset(style_key)
    except KeyError:
        preset = get_preset("cinematic")
        style_key = "cinematic"

    step_session.mark_step_generating(session, step_id)
    session = step_session.load_session(project_id)

    # Fresh seed every Generate / Regenerate so edits diverge
    edit_seed = secrets.randbelow(2**31 - 1) or 1

    try:
        # ── Analysis ────────────────────────────────────────────
        beat_result = detect_beats(str(music_path))
        beat_ts = list(beat_result.get("beat_timestamps") or beat_result.get("beats") or [])
        strengths = list(beat_result.get("beat_strengths") or [])
        song_duration = float(beat_result.get("duration") or 0)
        bpm = float(beat_result.get("bpm") or beat_result.get("tempo") or 100.0)
        if len(beat_ts) < 2:
            beat_ts = [round(i * 0.5, 3) for i in range(int(max(song_duration, 8) * 2) + 1)]
            strengths = [1.0] * len(beat_ts)

        # Music structure (extends Beat Detection — does not rewrite it)
        music_sections: list = []
        try:
            structure = detect_music_structure(str(music_path), beat_result=beat_result)
            music_sections = list(structure.get("sections") or [])
        except Exception as exc:  # noqa: BLE001 — keep generate resilient
            logger.warning("Music structure detection failed (%s) — using beat heuristic sections", exc)

        scenes, video_paths, default_video_id = _collect_scenes_for_sources(
            sources,
            song_duration=song_duration,
        )

        # ── Person Tracking (project-scoped) → Story Planner continuity ──
        tracking_sources = [
            {"id": vid, "path": path} for vid, path in video_paths.items()
        ]
        person_graph = track_project_people_safe(
            tracking_sources,
            scenes,
            project_id=str(project_id),
            step_id=step_id,
            event_type=session.get("event_type"),
        )

        # ── Wedding Knowledge Engine → Story Planning event priors ──
        apply_wedding_events_to_scenes_safe(
            scenes,
            event_type=session.get("event_type"),
            step_id=step_id,
        )

        beats = _beats_from_detection(
            beat_ts,
            strengths,
            song_duration or 60.0,
            sections=music_sections or None,
        )
        music_duration = song_duration or max(beats[-1].timestamp + 2.0, 12.0)

        # ── Unified Decision Flow → TimelinePlan ────────────────
        # Analysis → Story Planner → Decision Engine → TimelinePlan
        result = run_decision_flow(
            style_id=style_key,
            scenes=scenes,
            beats=beats,
            music_duration=music_duration,
            music_start=0.0,
            bpm=bpm,
            seed=edit_seed,
            apply_grade=True,
            project_id=str(project_id),
        )
        timeline_plan = result.timeline_plan
        if not timeline_plan.clips:
            raise RuntimeError("Decision Engine produced an empty TimelinePlan")

        out_dir = Path(settings.upload_dir) / "event_steps" / str(project_id)
        out_dir.mkdir(parents=True, exist_ok=True)
        timeline_path = out_dir / f"{step_id}_timeline.json"
        trace_path = out_dir / f"{step_id}_decision_trace.json"
        if person_graph is not None:
            save_person_graph(person_graph, out_dir / f"{step_id}_person_graph.json")
        if music_sections:
            import json

            (out_dir / f"{step_id}_music_structure.json").write_text(
                json.dumps(
                    {
                        "schema": "music_structure.v1",
                        "duration": song_duration,
                        "bpm": bpm,
                        "sections": music_sections,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
        critic_path = out_dir / f"{step_id}_critic.json"

        payload = save_timeline_plan_artifacts(
            timeline_plan,
            timeline_path=timeline_path,
            trace_path=trace_path,
            critic_path=critic_path,
            decision_trace=result.decision_trace,
            critic_report=result.critic_report,
            metadata={
                "event_step": step_id,
                "project_id": str(project_id),
                "source_clip_count": len(sources),
                "seed": edit_seed,
                "decision_flow": "v1",
            },
        )

        # ── Renderer executes TimelinePlan only (no creative overrides) ──
        music_start = float(timeline_plan.music_start or 0.0)
        clips = timeline_plan_to_execution_clips(
            timeline_plan,
            video_paths,
            default_video_id=default_video_id,
        )

        # Technical execution settings only — style creative picks live on the plan
        render_overrides = preset.render_overrides()
        cache_bust = int(time.time() * 1000)
        fade_in = min(0.25, float(render_overrides.get("fade_in") or 0.15))
        fade_out = min(0.35, float(render_overrides.get("fade_out") or 0.25))
        options = execution_render_options(
            timeline_plan,
            music_path=str(music_path),
            resolution=resolution,
            fps=int(render_overrides.get("fps") or 24),
            music_volume=float(render_overrides.get("music_volume") or 0.95),
            fade_in=fade_in,
            fade_out=fade_out,
            aspect_ratio=str(render_overrides.get("aspect_ratio") or "16:9"),
            prefer_gpu=False,
        )

        output_path = out_dir / f"{step_id}.mp4"
        render_result = render_timeline(clips, output_path, options)
        output_url = f"{_public_url(str(output_path))}?v={cache_bust}"

        session = step_session.load_session(project_id)
        step_session.mark_step_preview(
            session,
            step_id,
            output_path=str(output_path),
            output_url=output_url,
        )
        session = step_session.load_session(project_id)
        return {
            "project_id": str(project_id),
            "step_id": step_id,
            "status": "preview",
            "output_path": str(output_path),
            "output_url": output_url,
            "duration": render_result.duration,
            "file_size": render_result.file_size,
            "session": session,
            "music_start": music_start,
            "style_id": style_key,
            "profile_id": timeline_plan.profile_id,
            "clip_count": timeline_plan.clip_count,
            "source_clip_count": len(sources),
            "seed": edit_seed,
            "quality_score": result.critic_report.quality_score,
            "decision_trace_url": _public_url(str(trace_path)),
            "timeline_url": _public_url(str(timeline_path)),
            "critic_url": _public_url(str(critic_path)),
            "engine": "decision_engine_orchestrator_v1",
            "timeline_clip_count": len(payload.get("clips") or []),
        }
    except Exception as exc:
        logger.exception("Step generate failed project=%s step=%s", project_id, step_id)
        session = step_session.load_session(project_id)
        if session:
            step_session.mark_step_failed(session, step_id, str(exc))
        raise
