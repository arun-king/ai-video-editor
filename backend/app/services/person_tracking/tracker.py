"""
Person Tracking — project-scoped recurring people for Story continuity.

Pipeline
--------
Detect faces in uploaded clips → match into stable person_IDs (within project)
→ assign Bride / Groom / Family / Guests → attach continuity onto Scenes
→ Story Planner consumes ClipAnalysis.persons

Identity never leaves the current uploaded project.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from app.services.person_tracking.continuity import (
    apply_continuity_to_scenes,
    build_scene_continuity,
)
from app.services.person_tracking.detector import PersonTrackingError, collect_face_observations
from app.services.person_tracking.matcher import cluster_observations
from app.services.person_tracking.models import ProjectPersonGraph
from app.services.person_tracking.roles import assign_roles
from app.services.timeline.models import Scene

logger = logging.getLogger(__name__)


def track_project_people(
    sources: Sequence[Dict[str, str]],
    scenes: Sequence[Scene],
    *,
    project_id: Optional[str] = None,
    step_id: Optional[str] = None,
    event_type: Optional[str] = None,
    sample_fps: float = 1.0,
    match_threshold: float = 0.82,
) -> ProjectPersonGraph:
    """
    Run Person Tracking for the uploaded project media set.

    Parameters
    ----------
    sources:
        Local uploads ``[{id, path}, ...]`` belonging to this project only.
    scenes:
        Timeline Scene list (from highlight/scene detection) to bind people to.
    """
    observations = collect_face_observations(
        sources,
        scenes,
        sample_fps=sample_fps,
    )
    tracks = cluster_observations(observations, match_threshold=match_threshold)
    tracks = assign_roles(tracks, step_id=step_id, event_type=event_type)
    scene_persons = build_scene_continuity(
        scenes=scenes,
        tracks=tracks,
        observations=observations,
    )
    role_map = {t.person_id: t.role for t in tracks}

    graph = ProjectPersonGraph(
        project_id=project_id,
        step_id=step_id,
        event_type=event_type,
        tracks=tracks,
        observations=observations,
        scene_persons=scene_persons,
        role_map=role_map,
        meta={
            "sample_fps": sample_fps,
            "match_threshold": match_threshold,
            "source_count": len(sources),
            "scene_count": len(scenes),
            "scope": "project_upload_only",
            "identity_policy": "no_external_face_recognition",
        },
    )
    apply_continuity_to_scenes(scenes, scene_persons)
    logger.info(
        "Person tracking: %s tracks / %s observations (project=%s step=%s)",
        len(tracks),
        len(observations),
        project_id,
        step_id,
    )
    return graph


def track_project_people_safe(
    sources: Sequence[Dict[str, str]],
    scenes: Sequence[Scene],
    **kwargs: Any,
) -> Optional[ProjectPersonGraph]:
    """Best-effort wrapper — never fails the generate pipeline."""
    try:
        if not sources or not scenes:
            return None
        return track_project_people(sources, scenes, **kwargs)
    except PersonTrackingError as exc:
        logger.warning("Person tracking unavailable: %s", exc)
        return None
    except Exception as exc:  # noqa: BLE001 — keep generate resilient
        logger.warning("Person tracking failed: %s", exc)
        return None


def save_person_graph(graph: ProjectPersonGraph, path: Path) -> Path:
    """Persist person graph beside step artifacts (debug / Story QA)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(graph.to_dict(), indent=2), encoding="utf-8")
    return path
