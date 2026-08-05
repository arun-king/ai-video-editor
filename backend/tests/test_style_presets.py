"""Unit tests for editing style presets."""

from __future__ import annotations

import pytest

from app.services.styles.filters import color_grade_filter, motion_effect_filter, xfade_transition_name
from app.services.styles.presets import (
    STYLE_PRESETS,
    get_preset,
    list_presets,
    resolve_output_size,
)
from app.services.timeline.generator import generate_timeline
from app.services.timeline.models import Scene


def _beats(n=40, bpm=120.0):
    step = 60.0 / bpm
    return [round(i * step, 4) for i in range(n)]


def _scenes(n=8):
    out = []
    for i in range(n):
        out.append(
            Scene(
                id=f"s{i}",
                start=i * 5,
                end=i * 5 + 5,
                duration=5,
                highlight=0.5 + (i % 3) * 0.1,
                motion=0.3 + (i % 2) * 0.2,
                emotion=0.4,
                type="faces",
                labels=["faces"],
            )
        )
    return out


class TestPresetCatalog:
    def test_five_styles_exist(self):
        assert set(STYLE_PRESETS) == {
            "luxury_wedding",
            "romantic",
            "traditional",
            "cinematic",
            "instagram_reel",
        }
        assert len(list_presets()) == 5

    def test_get_preset_aliases(self):
        assert get_preset("Luxury Wedding").id == "luxury_wedding"
        assert get_preset("reel").id == "instagram_reel"
        assert get_preset("cinema").id == "cinematic"

    def test_unknown_style(self):
        with pytest.raises(KeyError):
            get_preset("vaporwave")

    def test_each_style_controls_required_axes(self):
        for preset in list_presets():
            assert preset.min_clip_duration > 0
            assert preset.preferred_clip_duration >= preset.min_clip_duration
            assert preset.max_clip_duration >= preset.preferred_clip_duration
            assert preset.transition_type in ("cut", "crossfade", "dissolve", "fade_black")
            assert preset.motion_effect in (
                "none",
                "slow_zoom",
                "gentle_zoom",
                "dynamic_zoom",
                "soft_drift",
                "film_push",
            )
            assert preset.music_sync_mode in ("loose", "balanced", "strict")
            assert preset.color_grade.saturation > 0
            cfg = preset.to_timeline_config()
            assert cfg.preferred_clip_duration == preset.preferred_clip_duration
            assert abs(
                cfg.weight_highlight
                + cfg.weight_emotion
                + cfg.weight_motion
                + cfg.weight_freshness
                + cfg.weight_story_fit
                - 1.0
            ) < 0.02

    def test_instagram_is_vertical(self):
        style = get_preset("instagram_reel")
        assert style.aspect_ratio == "9:16"
        assert resolve_output_size(style, "1080p") == (1080, 1920)
        assert resolve_output_size(style, "4k") == (2160, 3840)

    def test_luxury_is_slower_than_reel(self):
        luxury = get_preset("luxury_wedding")
        reel = get_preset("instagram_reel")
        assert luxury.preferred_clip_duration > reel.preferred_clip_duration
        assert luxury.crossfade_duration > reel.crossfade_duration


class TestStyleFilters:
    def test_color_grade_filter_contains_eq(self):
        grade = get_preset("cinematic").color_grade
        f = color_grade_filter(grade)
        assert "eq=" in f
        assert "colorbalance=" in f
        assert "vignette=" in f

    def test_motion_none(self):
        assert motion_effect_filter("none", width=1920, height=1080, fps=30, duration=2) is None

    def test_motion_zoom(self):
        f = motion_effect_filter("slow_zoom", width=1920, height=1080, fps=30, duration=2)
        assert f and "scale=" in f and "crop=" in f
        assert "zoompan=" not in f
        assert motion_effect_filter("hold", width=1920, height=1080, fps=30, duration=2) is None
        assert motion_effect_filter("pan_left", width=640, height=360, fps=30, duration=2)
        assert motion_effect_filter("zoom_out", width=640, height=360, fps=30, duration=2)

    def test_clip_variety_no_adjacent_same_motion(self):
        from app.services.styles.variety import assign_edit_variety

        looks = assign_edit_variety(
            style_id="cinematic",
            count=12,
            story_phases=["intro", "rising", "rising", "climax", "climax", "climax",
                           "climax", "outro", "outro", "rising", "climax", "outro"],
        )
        motions = [x["motion"] for x in looks]
        assert len(set(motions)) >= 4
        for a, b in zip(motions, motions[1:]):
            assert a != b
        transitions = {x["transition"] for x in looks[1:]}
        assert len(transitions) >= 2

    def test_romantic_vs_cinematic_look_differs(self):
        romantic = get_preset("romantic")
        cinematic = get_preset("cinematic")
        assert romantic.transition_type != cinematic.transition_type
        assert romantic.motion_effect != cinematic.motion_effect
        assert romantic.preferred_clip_duration > cinematic.preferred_clip_duration
        assert romantic.default_fps != cinematic.default_fps
        assert romantic.color_grade.soft_glow is True
        assert cinematic.color_grade.film_grain > 0
        assert "gblur=" in color_grade_filter(romantic.color_grade)
        assert "noise=" in color_grade_filter(cinematic.color_grade)

    def test_xfade_names(self):
        assert xfade_transition_name("dissolve") == "dissolve"
        assert xfade_transition_name("crossfade") == "fade"
        assert xfade_transition_name("fade_black") == "fadeblack"
        assert xfade_transition_name("wipeleft") == "wipeleft"


class TestStyleDrivenTimeline:
    def test_reel_produces_shorter_clips_than_luxury(self):
        luxury = get_preset("luxury_wedding")
        reel = get_preset("instagram_reel")
        beats = _beats(50)
        scenes = _scenes(10)

        lux_segs = generate_timeline(
            beat_timestamps=beats,
            scenes=scenes,
            config=luxury.to_timeline_config(),
            song_duration=25.0,
            validate=False,
            default_transition=luxury.transition_type,
            style_id=luxury.id,
        )
        reel_segs = generate_timeline(
            beat_timestamps=beats,
            scenes=scenes,
            config=reel.to_timeline_config(),
            song_duration=25.0,
            validate=False,
            default_transition=reel.transition_type,
            style_id=reel.id,
        )
        assert lux_segs and reel_segs
        avg_lux = sum(s.duration for s in lux_segs) / len(lux_segs)
        avg_reel = sum(s.duration for s in reel_segs) / len(reel_segs)
        assert avg_reel < avg_lux
        # Reels prefer hard cuts; allow a few soft joins for variety
        cut_ratio = sum(1 for s in reel_segs if s.transition == "cut") / len(reel_segs)
        assert cut_ratio >= 0.45
        # Motions must vary across the reel (not one effect on every clip)
        motions = {s.motion_effect for s in reel_segs}
        assert len(motions) >= 3
        fx_sets = {tuple(getattr(s, "visual_effects", []) or []) for s in reel_segs}
        assert len(fx_sets) >= 2
