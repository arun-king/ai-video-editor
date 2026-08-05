"""Unit tests for the Intelligent Timeline Generation Algorithm."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.services.timeline.export import export_timeline_json, segments_to_dict
from app.services.timeline.generator import (
    TimelineGeneratorError,
    generate_timeline,
    generate_timeline_json,
)
from app.services.timeline.models import Scene, TimelineConfig
from app.services.timeline.music_analysis import beats_from_timestamps, build_beat_intervals
from app.services.timeline.validation import (
    TimelineValidationError,
    validate_beat_alignment,
    validate_no_adjacent_duplicates,
    validate_smooth_pacing,
    validate_timeline,
)


def _make_scenes(n: int = 6, duration: float = 5.0) -> list[Scene]:
    scenes = []
    for i in range(n):
        start = i * duration
        scenes.append(
            Scene(
                id=f"s{i}",
                start=start,
                end=start + duration,
                duration=duration,
                highlight=0.4 + (i % 5) * 0.1,
                motion=0.3 + (i % 3) * 0.2,
                emotion=0.2 + (i % 4) * 0.15,
                type=["faces", "smiles", "dancing", "motion", "ambient", "faces"][i % 6],
                labels=[["faces"], ["smiles"], ["dancing"], ["motion"], ["ambient"], ["faces"]][i % 6],
                video_id="vid-1",
            )
        )
    return scenes


def _steady_beats(count: int = 40, bpm: float = 120.0) -> list[float]:
    interval = 60.0 / bpm
    return [round(i * interval, 4) for i in range(count)]


class TestBeatIntervals:
    def test_intervals_respect_max_clip_duration(self):
        config = TimelineConfig(
            min_clip_duration=1.5,
            max_clip_duration=3.0,
            preferred_clip_duration=2.5,
        )
        beats = beats_from_timestamps(_steady_beats(30, bpm=120))  # 0.5s between beats
        intervals = build_beat_intervals(beats, config=config, song_duration=20.0)
        assert intervals
        for iv in intervals:
            assert iv.duration <= config.max_clip_duration + 1e-6
            assert iv.duration > 0

    def test_configurable_preferred_duration(self):
        short = TimelineConfig(min_clip_duration=1.0, max_clip_duration=2.0, preferred_clip_duration=1.5)
        long = TimelineConfig(min_clip_duration=2.0, max_clip_duration=5.0, preferred_clip_duration=4.0)
        beats = beats_from_timestamps(_steady_beats(50, bpm=120))
        short_iv = build_beat_intervals(beats, config=short, song_duration=25.0)
        long_iv = build_beat_intervals(beats, config=long, song_duration=25.0)
        assert short_iv and long_iv
        avg_short = sum(i.duration for i in short_iv) / len(short_iv)
        avg_long = sum(i.duration for i in long_iv) / len(long_iv)
        assert avg_short < avg_long


class TestTimelineGeneration:
    def test_beat_aligned_cuts(self):
        config = TimelineConfig(
            min_clip_duration=1.5,
            max_clip_duration=3.0,
            preferred_clip_duration=2.0,
            forbid_adjacent_duplicate=True,
        )
        segments = generate_timeline(
            beat_timestamps=_steady_beats(40),
            scenes=_make_scenes(8),
            config=config,
            song_duration=20.0,
            validate=True,
        )
        assert segments
        errors = validate_beat_alignment(segments)
        assert errors == []
        # Every cut lands on a beat timestamp from the grid (within tolerance)
        beat_set = set(_steady_beats(40))
        for seg in segments:
            assert any(abs(seg.beat_start - b) < 1e-3 for b in beat_set)
            assert any(abs(seg.beat_end - b) < 1e-3 for b in beat_set) or seg.beat_end > max(beat_set)

    def test_no_duplicate_adjacent_clips(self):
        config = TimelineConfig(
            min_clip_duration=1.5,
            max_clip_duration=3.0,
            preferred_clip_duration=2.0,
            forbid_adjacent_duplicate=True,
            recent_history_size=3,
        )
        segments = generate_timeline(
            beat_timestamps=_steady_beats(50),
            scenes=_make_scenes(8),
            config=config,
            song_duration=25.0,
        )
        assert len(segments) >= 2
        assert validate_no_adjacent_duplicates(segments) == []
        for i in range(1, len(segments)):
            assert segments[i].scene_id != segments[i - 1].scene_id

    def test_smooth_pacing(self):
        config = TimelineConfig(
            min_clip_duration=1.5,
            max_clip_duration=3.0,
            preferred_clip_duration=2.5,
            max_duration_jump_ratio=2.0,
        )
        segments = generate_timeline(
            beat_timestamps=_steady_beats(40),
            scenes=_make_scenes(8),
            config=config,
            song_duration=20.0,
            enforce_pacing=True,
        )
        # Hard validation
        assert validate_smooth_pacing(segments, config) == []

    def test_configurable_clip_durations_applied(self):
        config = TimelineConfig(
            min_clip_duration=2.0,
            max_clip_duration=2.5,
            preferred_clip_duration=2.0,
        )
        segments = generate_timeline(
            beat_timestamps=_steady_beats(40, bpm=120),
            scenes=_make_scenes(8, duration=6.0),
            config=config,
            song_duration=20.0,
            validate=False,
        )
        assert segments
        for seg in segments[:-1]:  # last may be residual
            assert seg.duration <= config.max_clip_duration + 0.05
            assert seg.duration >= config.min_clip_duration * 0.5

    def test_prefers_high_highlight_when_fresh(self):
        scenes = [
            Scene(id="low", start=0, end=5, duration=5, highlight=0.1, motion=0.1, emotion=0.1, type="ambient"),
            Scene(id="high", start=5, end=10, duration=5, highlight=0.95, motion=0.5, emotion=0.6, type="smiles", labels=["smiles"]),
            Scene(id="mid", start=10, end=15, duration=5, highlight=0.5, motion=0.4, emotion=0.4, type="faces", labels=["faces"]),
        ]
        segments = generate_timeline(
            beat_timestamps=_steady_beats(20),
            scenes=scenes,
            config=TimelineConfig(preferred_clip_duration=2.0, min_clip_duration=1.5, max_clip_duration=3.0),
            song_duration=10.0,
            validate=False,
        )
        assert segments
        # First pick should be the high-highlight scene (or appear early)
        first_ids = [s.scene_id for s in segments[:3]]
        assert "high" in first_ids

    def test_rejects_empty_beats(self):
        with pytest.raises(TimelineGeneratorError):
            generate_timeline(beat_timestamps=[], scenes=_make_scenes(3))

    def test_rejects_empty_scenes(self):
        with pytest.raises(TimelineGeneratorError):
            generate_timeline(beat_timestamps=_steady_beats(10), scenes=[])


class TestTimelineJsonExport:
    def test_export_timeline_json_structure(self, tmp_path: Path):
        config = TimelineConfig(preferred_clip_duration=2.0, min_clip_duration=1.5, max_clip_duration=3.0)
        out = tmp_path / "timeline.json"
        payload = generate_timeline_json(
            beat_timestamps=_steady_beats(30),
            scenes=_make_scenes(6),
            output_path=out,
            config=config,
            song_duration=15.0,
            metadata={"projectId": "test"},
        )
        assert out.is_file()
        loaded = json.loads(out.read_text(encoding="utf-8"))
        assert loaded["version"] == 1
        assert "clips" in loaded
        assert loaded["clipCount"] == len(loaded["clips"])
        assert loaded["settings"]["minClipDuration"] == config.min_clip_duration
        assert loaded["settings"]["maxClipDuration"] == config.max_clip_duration
        assert loaded["metadata"]["projectId"] == "test"
        assert payload == loaded

        # Clip schema keys
        clip = loaded["clips"][0]
        for key in ("sceneId", "start", "end", "duration", "beatStart", "beatEnd", "score"):
            assert key in clip

    def test_segments_to_dict_duration(self):
        segments = generate_timeline(
            beat_timestamps=_steady_beats(20),
            scenes=_make_scenes(5),
            config=TimelineConfig(preferred_clip_duration=2.0),
            song_duration=10.0,
            validate=False,
        )
        data = segments_to_dict(segments)
        assert data["duration"] == pytest.approx(segments[-1].timeline_end)


class TestValidation:
    def test_adjacent_duplicate_detected(self):
        from app.services.timeline.models import TimelineSegment

        segs = [
            TimelineSegment(
                scene_id="a", source_start=0, source_end=2,
                timeline_start=0, timeline_end=2, beat_start=0, beat_end=2,
            ),
            TimelineSegment(
                scene_id="a", source_start=0, source_end=2,
                timeline_start=2, timeline_end=4, beat_start=2, beat_end=4,
            ),
        ]
        errors = validate_no_adjacent_duplicates(segs)
        assert errors
        with pytest.raises(TimelineValidationError):
            validate_timeline(segs, TimelineConfig(), enforce_pacing=False, enforce_diversity=False)
