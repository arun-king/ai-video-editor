"""Timeline endpoints — generate, fetch, and update project timelines."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DBSession
from app.models.timeline import Timeline
from app.schemas.timeline import TimelineGenerateRequest, TimelineGenerateResponse
from app.services import timeline_service
from app.services.styles.presets import get_preset
from app.services.timeline.models import TimelineConfig

router = APIRouter(prefix="/timeline", tags=["Timeline"])


@router.post(
    "/{project_id}/generate",
    response_model=TimelineGenerateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate beat-aligned timeline.json from beats + highlights",
)
def generate_timeline(
    project_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    body: TimelineGenerateRequest | None = None,
):
    """
    Intelligent timeline generation with optional editing style preset.
    Style controls clip duration, transitions, scoring (music sync), and look metadata.
    """
    opts = body or TimelineGenerateRequest()

    style = None
    style_payload = None
    default_transition = "cut"
    if opts.style_id:
        try:
            style = get_preset(opts.style_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        config = style.to_timeline_config()
        default_transition = style.transition_type if style.transition_type != "fade_black" else "crossfade"
        style_payload = {
            **style.to_dict(),
            "render": style.render_overrides(),
        }
        # Allow explicit overrides on top of style
        if opts.min_clip_duration is not None:
            config.min_clip_duration = opts.min_clip_duration
        if opts.max_clip_duration is not None:
            config.max_clip_duration = opts.max_clip_duration
        if opts.preferred_clip_duration is not None:
            config.preferred_clip_duration = opts.preferred_clip_duration
        if opts.max_duration_jump_ratio is not None:
            config.max_duration_jump_ratio = opts.max_duration_jump_ratio
        config.forbid_adjacent_duplicate = opts.forbid_adjacent_duplicate
        name = opts.name if opts.name != "Auto Timeline" else f"{style.name} Timeline"
    else:
        min_d = opts.min_clip_duration if opts.min_clip_duration is not None else 1.5
        max_d = opts.max_clip_duration if opts.max_clip_duration is not None else 4.0
        pref = opts.preferred_clip_duration if opts.preferred_clip_duration is not None else 2.5
        jump = opts.max_duration_jump_ratio if opts.max_duration_jump_ratio is not None else 2.0
        if min_d > max_d:
            raise HTTPException(status_code=422, detail="min_clip_duration cannot exceed max_clip_duration")
        if not (min_d <= pref <= max_d):
            raise HTTPException(
                status_code=422,
                detail="preferred_clip_duration must be between min and max clip duration",
            )
        config = TimelineConfig(
            min_clip_duration=min_d,
            max_clip_duration=max_d,
            preferred_clip_duration=pref,
            forbid_adjacent_duplicate=opts.forbid_adjacent_duplicate,
            max_duration_jump_ratio=jump,
        )
        name = opts.name

    result = timeline_service.generate_project_timeline(
        db,
        project_id=project_id,
        user_id=current_user.id,
        config=config,
        name=name,
        default_transition=default_transition,
        style=style_payload,
    )
    return TimelineGenerateResponse(**result)


@router.get("/{project_id}")
def get_timeline(
    project_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Retrieve the active timeline (including timeline.json contents)."""
    return timeline_service.get_active_timeline(
        db, project_id=project_id, user_id=current_user.id
    )


@router.put("/{project_id}")
def update_timeline(
    project_id: UUID,
    body: dict,
    db: DBSession,
    current_user: CurrentUser,
):
    """Save manual edits to a project's active timeline clips."""
    from app.models.project import Project

    project = db.get(Project, project_id)
    if project is None or project.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Project not found")

    row = db.scalars(
        select(Timeline)
        .where(Timeline.project_id == project_id, Timeline.is_active.is_(True))
        .order_by(Timeline.version.desc())
        .limit(1)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="No active timeline to update")

    clips = body.get("clips")
    if clips is None:
        raise HTTPException(status_code=422, detail="clips array is required")

    for i in range(1, len(clips)):
        a = clips[i - 1].get("sceneId") if isinstance(clips[i - 1], dict) else None
        b = clips[i].get("sceneId") if isinstance(clips[i], dict) else None
        if a is not None and a == b:
            raise HTTPException(
                status_code=422,
                detail=f"Adjacent duplicate sceneId at clips {i-1}/{i}",
            )

    row.clips = clips
    if "settings" in body and isinstance(body["settings"], dict):
        row.settings = {**(row.settings or {}), **body["settings"]}
    db.commit()
    return {"message": "Timeline updated", "project_id": str(project_id), "timeline_id": str(row.id)}
