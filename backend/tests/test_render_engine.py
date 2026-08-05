"""Unit tests for the FFmpeg rendering engine."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.services.render.engine import (
    RenderClip,
    RenderEngineError,
    RenderOptions,
    build_ffmpeg_command,
    build_filter_complex,
    clips_from_timeline_json,
    parse_resolution,
    render_timeline,
)
from app.services.render.gpu import detect_best_encoder, encoder_args


class TestResolution:
    def test_1080p(self):
        assert parse_resolution("1080p") == (1920, 1080)
        assert parse_resolution("1920x1080") == (1920, 1080)

    def test_4k(self):
        assert parse_resolution("4k") == (3840, 2160)
        assert parse_resolution("3840x2160") == (3840, 2160)

    def test_invalid(self):
        with pytest.raises(RenderEngineError):
            parse_resolution("720p")


class TestFilterGraph:
    def test_concat_and_xfade_labels(self):
        clips = [
            RenderClip(path="a.mp4", source_start=0, source_end=2),
            RenderClip(path="b.mp4", source_start=1, source_end=3, transition="crossfade"),
        ]
        fc, v, a, dur = build_filter_complex(
            clips,
            width=1920,
            height=1080,
            fps=30,
            crossfade=0.5,
            fade_in=0.5,
            fade_out=0.5,
            has_music=True,
            music_volume=0.8,
            music_input_index=2,
        )
        assert "xfade" in fc
        assert "fade=t=in" in fc
        assert "fade=t=out" in fc
        assert "afade" in fc
        assert v == "vout"
        assert a == "aout"
        assert dur == pytest.approx(3.5, abs=0.01)  # 2+2-0.5

    def test_hard_cut_concat(self):
        clips = [
            RenderClip(path="a.mp4", source_start=0, source_end=1.5),
            RenderClip(path="b.mp4", source_start=0, source_end=1.5),
        ]
        fc, v, a, dur = build_filter_complex(
            clips,
            width=1920,
            height=1080,
            fps=30,
            crossfade=0.0,
            fade_in=0.0,
            fade_out=0.0,
            has_music=False,
            music_volume=1.0,
            silence_input_index=2,
        )
        assert "concat=" in fc
        assert "xfade" not in fc
        assert dur == pytest.approx(3.0)


class TestCommandBuild:
    def test_command_includes_encoder_and_maps(self, tmp_path: Path):
        a = tmp_path / "a.mp4"
        b = tmp_path / "b.mp4"
        a.write_bytes(b"x")
        b.write_bytes(b"x")
        music = tmp_path / "m.mp3"
        music.write_bytes(b"x")
        out = tmp_path / "out.mp4"

        clips = [
            RenderClip(path=str(a), source_start=0, source_end=2),
            RenderClip(path=str(b), source_start=0, source_end=2),
        ]
        opts = RenderOptions(
            resolution="1080p",
            crossfade_duration=0.4,
            fade_in=0.5,
            fade_out=0.5,
            music_path=str(music),
            prefer_gpu=False,
        )
        cmd, dur, enc = build_ffmpeg_command(clips, out, opts)
        assert cmd[0].endswith("ffmpeg") or cmd[0] == "ffmpeg"
        assert "-filter_complex" in cmd
        assert "-map" in cmd
        assert str(out) in cmd
        assert enc.name == "libx264"
        assert dur > 0


class TestTimelineMapping:
    def test_clips_from_timeline_json(self, tmp_path: Path):
        p = tmp_path / "v.mp4"
        p.write_bytes(b"x")
        timeline = {
            "clips": [
                {
                    "index": 0,
                    "sceneId": "vid-1:0",
                    "videoId": "vid-1",
                    "sourceStart": 1.0,
                    "sourceEnd": 3.0,
                    "transition": "crossfade",
                }
            ]
        }
        clips = clips_from_timeline_json(timeline, {"vid-1": str(p)})
        assert len(clips) == 1
        assert clips[0].source_start == 1.0
        assert clips[0].duration == 2.0


class TestGpuHelpers:
    def test_detect_encoder_returns_something(self):
        enc = detect_best_encoder(prefer_gpu=True)
        assert enc.name
        args = encoder_args(enc)
        assert "-c:v" in args


@pytest.mark.integration
def test_render_two_clips_1080p(tmp_path: Path):
    """Optional integration test — requires ffmpeg on PATH."""
    import shutil
    import subprocess

    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg not installed")

    a = tmp_path / "a.mp4"
    b = tmp_path / "b.mp4"
    music = tmp_path / "m.wav"
    out = tmp_path / "out.mp4"

    for path, color in ((a, "red"), (b, "blue")):
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi",
                "-i", f"color=c={color}:s=640x360:d=2:r=30",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path),
            ],
            check=True,
            capture_output=True,
        )
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=f=440:d=5", str(music)],
        check=True,
        capture_output=True,
    )

    clips = [
        RenderClip(path=str(a), source_start=0, source_end=1.5, transition="crossfade"),
        RenderClip(path=str(b), source_start=0, source_end=1.5, transition="crossfade"),
    ]
    result = render_timeline(
        clips,
        out,
        RenderOptions(
            resolution="1080p",
            fps=30,
            crossfade_duration=0.4,
            fade_in=0.3,
            fade_out=0.3,
            music_path=str(music),
            prefer_gpu=False,
        ),
    )
    assert out.is_file()
    assert result.width == 1920 and result.height == 1080
    assert result.file_size > 0
