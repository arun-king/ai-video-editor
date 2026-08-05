"""Project-level timeline generation using beats + highlight/scene analyses."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ai_analysis import AIAnalysis, AnalysisStatus, AnalysisType
from app.models.music import Music, MusicStatus
from app.models.project import Project
from app.models.timeline import Timeline
from app.models.video import Video
from app.services.timeline.generator import (
    TimelineGeneratorError,
    default_timeline_path,
    generate_timeline_json,
    scenes_from_highlights,
    scenes_from_scene_detection,
)
from app.services.timeline.models import Scene, TimelineConfig

logger = logging.getLogger(__name__)


def _assert_project_owner(db: Session, project_id: UUID, user_id: UUID) -> Project:
    project = db.get(Project, project_id)
    if project is None or project.owner_id != user_id:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _load_beats(db: Session, project_id: UUID) -> tuple[List[float], Optional[float], Optional[str]]:
    music = db.scalars(
        select(Music)
        .where(Music.project_id == project_id, Music.status == MusicStatus.ANALYZED)
        .order_by(Music.created_at.desc())
    ).first()
    if music is None:
        music = db.scalars(
            select(Music).where(Music.project_id == project_id).order_by(Music.created_at.desc())
        ).first()
    if music is None:
        raise HTTPException(status_code=404, detail="No music track found for this project")

    beats_data = music.beats or {}
    timestamps = beats_data.get("beat_timestamps") or beats_data.get("timestamps") or []
    if not timestamps:
        raise HTTPException(
            status_code=422,
            detail="Music has no beat timestamps — run beat detection first",
        )
    strengths = beats_data.get("beat_strengths") or beats_data.get("strengths") or []
    return (
        [float(t) for t in timestamps],
        [float(s) for s in strengths] if strengths else None,
        music.duration,
        str(music.id),
    )


def _load_scenes(db: Session, project_id: UUID) -> List[Scene]:
    videos = db.scalars(select(Video).where(Video.project_id == project_id)).all()
    if not videos:
        raise HTTPException(status_code=404, detail="No videos in this project")

    scenes: List[Scene] = []
    for video in videos:
        # Prefer highlight scoring results
        highlight = db.scalars(
            select(AIAnalysis)
            .where(
                AIAnalysis.video_id == video.id,
                AIAnalysis.analysis_type == AnalysisType.CLIP_SCORING,
                AIAnalysis.status == AnalysisStatus.COMPLETED,
            )
            .order_by(AIAnalysis.created_at.desc())
            .limit(1)
        ).first()
        if highlight and highlight.result:
            payload = {**highlight.result, "video_id": str(video.id)}
            for s in scenes_from_highlights(payload):
                s.id = f"{video.id}:{s.id}"
                s.video_id = str(video.id)
                scenes.append(s)
            continue

        scene_row = db.scalars(
            select(AIAnalysis)
            .where(
                AIAnalysis.video_id == video.id,
                AIAnalysis.analysis_type == AnalysisType.SCENE_DETECTION,
                AIAnalysis.status == AnalysisStatus.COMPLETED,
            )
            .order_by(AIAnalysis.created_at.desc())
            .limit(1)
        ).first()
        if scene_row and scene_row.result:
            for s in scenes_from_scene_detection(scene_row.result, video_id=str(video.id)):
                s.id = f"{video.id}:{s.id}"
                scenes.append(s)

    if not scenes:
        raise HTTPException(
            status_code=422,
            detail="No scored scenes found — run scene/highlight detection first",
        )
    return scenes


def generate_project_timeline(
    db: Session,
    *,
    project_id: UUID,
    user_id: UUID,
    config: TimelineConfig,
    name: str = "Auto Timeline",
    default_transition: str = "cut",
    style: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Build timeline from project music beats + video analyses,
    persist Timeline row, and write timeline.json.
    """
    _assert_project_owner(db, project_id, user_id)
    beat_timestamps, beat_strengths, song_duration, music_id = _load_beats(db, project_id)
    scenes = _load_scenes(db, project_id)

    out_path = default_timeline_path(str(project_id))
    try:
        payload = generate_timeline_json(
            beat_timestamps=beat_timestamps,
            scenes=scenes,
            output_path=out_path,
            config=config,
            song_duration=song_duration,
            beat_strengths=beat_strengths,
            metadata={
                "projectId": str(project_id),
                "musicId": music_id,
                "sceneCount": len(scenes),
                "styleId": (style or {}).get("id"),
                "beatCount": len(beat_timestamps),
                "beatTimestamps": beat_timestamps[:400],
                "beatStrengths": (beat_strengths or [])[:400],
            },
            default_transition=default_transition,
            style=style,
        )
    except TimelineGeneratorError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    # Deactivate previous active timelines
    existing = db.scalars(
        select(Timeline).where(Timeline.project_id == project_id, Timeline.is_active.is_(True))
    ).all()
    next_version = 1
    for row in existing:
        row.is_active = False
        next_version = max(next_version, row.version + 1)

    timeline = Timeline(
        project_id=project_id,
        name=name,
        version=next_version,
        clips=payload.get("clips"),
        settings={
            **(payload.get("settings") or {}),
            "timelineJsonPath": str(out_path),
            "duration": payload.get("duration"),
        },
        is_active=True,
    )
    db.add(timeline)
    db.commit()
    db.refresh(timeline)

    return {
        "project_id": project_id,
        "timeline_id": timeline.id,
        "timeline_json_path": str(out_path),
        "timeline": payload,
    }


def get_active_timeline(db: Session, *, project_id: UUID, user_id: UUID) -> Dict[str, Any]:
    _assert_project_owner(db, project_id, user_id)
    row = db.scalars(
        select(Timeline)
        .where(Timeline.project_id == project_id, Timeline.is_active.is_(True))
        .order_by(Timeline.version.desc())
        .limit(1)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="No active timeline for this project")

    json_path = (row.settings or {}).get("timelineJsonPath")
    timeline_obj: Dict[str, Any]
    if json_path and Path(json_path).is_file():
        import json
        timeline_obj = json.loads(Path(json_path).read_text(encoding="utf-8"))
    else:
        timeline_obj = {
            "version": row.version,
            "duration": (row.settings or {}).get("duration", 0),
            "clipCount": len(row.clips or []),
            "clips": row.clips or [],
            "settings": row.settings or {},
            "metadata": {"projectId": str(project_id)},
        }

    return {
        "project_id": str(project_id),
        "timeline_id": str(row.id),
        "timeline": timeline_obj,
    }
