"""GPU / hardware encoder detection for FFmpeg."""

from __future__ import annotations

import logging
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from typing import List, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class VideoEncoder:
    name: str  # e.g. h264_nvenc, libx264
    codec: str  # h264 | hevc
    hwaccel: Optional[str]  # cuda | qsv | d3d11va | None — decode accel (optional)
    label: str


# Preference order: NVIDIA → Intel QSV → AMD AMF → Apple → CPU
# hwaccel left None for NVENC: software decode + GPU encode avoids CUDA init
# failures on machines that list nvenc but can't load nvcuda.dll.
_H264_CANDIDATES = (
    VideoEncoder("h264_nvenc", "h264", None, "NVIDIA NVENC"),
    VideoEncoder("h264_qsv", "h264", None, "Intel Quick Sync"),
    VideoEncoder("h264_amf", "h264", None, "AMD AMF"),
    VideoEncoder("h264_videotoolbox", "h264", None, "Apple VideoToolbox"),
    VideoEncoder("libx264", "h264", None, "CPU libx264"),
)

_CPU_ENCODER = VideoEncoder("libx264", "h264", None, "CPU libx264")


def _list_encoders() -> set[str]:
    try:
        result = subprocess.run(
            [settings.ffmpeg_path, "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        available = set()
        for line in (result.stdout or "").splitlines():
            parts = line.strip().split()
            if len(parts) >= 2 and parts[0].startswith("V"):
                available.add(parts[1])
        return available
    except Exception as exc:
        logger.warning("Failed to probe FFmpeg encoders: %s", exc)
        return set()


def _encoder_smoke_test(encoder_name: str) -> bool:
    """Quick encode of a 1-frame test pattern to verify the encoder actually works."""
    try:
        result = subprocess.run(
            [
                settings.ffmpeg_path,
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=c=black:s=64x64:d=0.04",
                "-frames:v",
                "1",
                "-c:v",
                encoder_name,
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        return result.returncode == 0
    except Exception as exc:
        logger.debug("Encoder smoke test failed for %s: %s", encoder_name, exc)
        return False


@lru_cache(maxsize=2)
def detect_best_encoder(*, prefer_gpu: bool = True) -> VideoEncoder:
    """Return the best available H.264 encoder (GPU if present and working)."""
    if not prefer_gpu:
        return _CPU_ENCODER

    available = _list_encoders()
    for enc in _H264_CANDIDATES:
        if enc.name == "libx264":
            return enc
        if enc.name not in available:
            continue
        if _encoder_smoke_test(enc.name):
            logger.info("Selected video encoder: %s (%s)", enc.name, enc.label)
            return enc
        logger.warning("Encoder %s listed but smoke test failed — skipping", enc.name)

    return _CPU_ENCODER


def encoder_args(encoder: VideoEncoder, *, crf: int = 20, bitrate: Optional[str] = None) -> List[str]:
    """FFmpeg -c:v / quality flags for the chosen encoder."""
    args = ["-c:v", encoder.name]
    if encoder.name == "libx264":
        args += ["-preset", "medium", "-crf", str(crf)]
    elif encoder.name == "h264_nvenc":
        args += ["-preset", "p4", "-rc", "vbr", "-cq", str(crf), "-b:v", bitrate or "0"]
    elif encoder.name == "h264_qsv":
        args += ["-global_quality", str(crf)]
        if bitrate:
            args += ["-b:v", bitrate]
    elif encoder.name == "h264_amf":
        args += ["-quality", "balanced", "-rc", "cqp", "-qp_i", str(crf), "-qp_p", str(crf)]
    elif encoder.name == "h264_videotoolbox":
        args += ["-b:v", bitrate or "8M", "-allow_sw", "1"]
    else:
        args += ["-b:v", bitrate or "8M"]
    return args


def target_bitrate(resolution: str) -> str:
    """Sensible default bitrates for 1080p / 4K."""
    res = resolution.lower().replace(" ", "")
    if res in ("3840x2160", "4k", "2160p", "uhd"):
        return "35M"
    return "8M"
