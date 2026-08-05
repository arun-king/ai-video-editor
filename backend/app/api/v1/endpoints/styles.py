"""Style preset endpoints — list and inspect editing styles."""

from fastapi import APIRouter, HTTPException

from app.schemas.style import ColorGradeOut, StyleListResponse, StylePresetOut
from app.services.styles.presets import get_preset, list_presets

router = APIRouter(prefix="/styles", tags=["Styles"])


def _to_out(preset) -> StylePresetOut:
    g = preset.color_grade
    return StylePresetOut(
        id=preset.id,
        name=preset.name,
        description=preset.description,
        min_clip_duration=preset.min_clip_duration,
        max_clip_duration=preset.max_clip_duration,
        preferred_clip_duration=preset.preferred_clip_duration,
        transition_type=preset.transition_type,
        crossfade_duration=preset.crossfade_duration,
        fade_in=preset.fade_in,
        fade_out=preset.fade_out,
        color_grade=ColorGradeOut(**{
            "contrast": g.contrast,
            "brightness": g.brightness,
            "saturation": g.saturation,
            "gamma": g.gamma,
            "rs": g.rs,
            "gs": g.gs,
            "bs": g.bs,
            "vignette": g.vignette,
            "vignette_angle": g.vignette_angle,
            "warm_tint": g.warm_tint,
            "soft_glow": getattr(g, "soft_glow", False),
            "film_grain": getattr(g, "film_grain", 0.0),
        }),
        motion_effect=preset.motion_effect,
        music_sync_mode=preset.music_sync_mode,
        music_volume=preset.music_volume,
        beat_snap_strength=preset.beat_snap_strength,
        aspect_ratio=preset.aspect_ratio,
        default_fps=preset.default_fps,
        tags=list(preset.tags),
        weights={
            "highlight": preset.weight_highlight,
            "emotion": preset.weight_emotion,
            "motion": preset.weight_motion,
            "freshness": preset.weight_freshness,
            "storyFit": preset.weight_story_fit,
        },
    )


@router.get("", response_model=StyleListResponse, summary="List editing style presets")
def list_styles():
    styles = [_to_out(p) for p in list_presets()]
    return StyleListResponse(styles=styles, count=len(styles))


@router.get("/{style_id}", response_model=StylePresetOut, summary="Get a style preset by id")
def get_style(style_id: str):
    try:
        return _to_out(get_preset(style_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
