"""
Music Structure Detection — section timestamps on top of existing Beat Detection.

Reuses ``detect_beats`` (BPM / timestamps / strengths). Does **not** rewrite
the beat-tracking core.

Sections (with start/end timestamps):
  intro | verse | pre-chorus | chorus | bridge | drop | outro

See MUSIC_STRUCTURE_INTEGRATION.md.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from app.services.beat_detection_service import BeatDetectionError, detect_beats
from app.services.timeline.models import Beat

logger = logging.getLogger(__name__)

SECTION_LABELS = (
    "intro",
    "verse",
    "pre-chorus",
    "chorus",
    "bridge",
    "drop",
    "outro",
)


def detect_music_structure(
    file_path: str | Path,
    *,
    beat_result: Optional[dict] = None,
) -> dict:
    """
    Detect musical form sections with timestamps.

    Parameters
    ----------
    file_path:
        Local audio path (same uploads as Beat Detection).
    beat_result:
        Optional output of ``detect_beats`` — reused for duration/BPM/strengths
        so we do not re-run beat tracking unless needed.
    """
    import librosa

    path = Path(file_path)
    if not path.is_file():
        raise BeatDetectionError(f"File not found: {path}")

    beats = beat_result if isinstance(beat_result, dict) else None
    if beats is None:
        beats = detect_beats(path)

    duration = float(beats.get("duration") or 0.0)
    bpm = float(beats.get("bpm") or beats.get("tempo") or 100.0)
    beat_timestamps = list(beats.get("beat_timestamps") or [])
    beat_strengths = list(beats.get("beat_strengths") or [])

    try:
        y, sr = librosa.load(str(path), sr=None, mono=True)
    except Exception as exc:
        logger.warning("Structure load failed for %s: %s — using beat fallback", path, exc)
        sections = _fallback_sections_from_beats(
            beat_timestamps, beat_strengths, duration or 0.0
        )
        return _structure_payload(path, duration, bpm, sections, source="beat_fallback")

    if y is None or len(y) == 0:
        sections = _fallback_sections_from_beats(beat_timestamps, beat_strengths, duration)
        return _structure_payload(path, duration, bpm, sections, source="beat_fallback")

    duration = float(librosa.get_duration(y=y, sr=sr)) if duration <= 0 else duration
    hop = 512
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    times = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop)

    # Align onset length to rms
    n = min(len(rms), len(onset), len(times))
    rms = rms[:n].astype(float)
    onset = onset[:n].astype(float)
    times = times[:n].astype(float)

    if n < 4 or duration < 4.0:
        sections = [
            {"label": "verse", "start": 0.0, "end": round(max(duration, 1.0), 3)}
        ]
        return _structure_payload(path, duration, bpm, sections, source="short_track")

    # Novelty from smoothed energy derivative + onset
    rms_n = _normalize(rms)
    onset_n = _normalize(onset)
    smooth = _moving_average(rms_n, max(3, n // 40))
    novelty = np.abs(np.diff(smooth, prepend=smooth[0]))
    novelty = _normalize(0.65 * novelty + 0.35 * onset_n)

    boundaries = _pick_boundaries(times, novelty, duration, bpm=bpm)
    segments = _segments_from_boundaries(boundaries, duration)
    labeled = _label_segments(segments, times, rms_n, onset_n, duration)

    return _structure_payload(path, duration, bpm, labeled, source="energy_novelty")


def annotate_beats_with_structure(
    timestamps: Sequence[float],
    strengths: Sequence[float] | None,
    sections: Sequence[Dict[str, Any]],
    *,
    song_duration: float = 0.0,
) -> List[Beat]:
    """Stamp each beat with the structure section covering its timestamp."""
    spans = _normalized_sections(sections, song_duration)
    beats: List[Beat] = []
    for i, ts in enumerate(timestamps):
        t = float(ts)
        strength = float(strengths[i]) if strengths and i < len(strengths) else 1.0
        section = section_at_time(spans, t) or "verse"
        beats.append(Beat(id=i, timestamp=round(t, 4), strength=strength, section=section))
    return beats


def section_at_time(sections: Sequence[Dict[str, Any]], t: float) -> Optional[str]:
    if not sections:
        return None
    t = float(t)
    for i, sec in enumerate(sections):
        start = float(sec.get("start", 0.0) or 0.0)
        end = float(sec.get("end", 0.0) or 0.0)
        last = i == len(sections) - 1
        if last:
            if t >= start - 1e-6:
                return _normalize_label(str(sec.get("label") or "verse"))
        elif start - 1e-6 <= t < end - 1e-9:
            return _normalize_label(str(sec.get("label") or "verse"))
    return _normalize_label(str(sections[-1].get("label") or "verse"))


def structure_spans_from_beats(beats: Sequence[Beat]) -> List[Dict[str, Any]]:
    """Collapse consecutive Beat.section values into timestamped spans."""
    if not beats:
        return []
    ordered = sorted(beats, key=lambda b: float(b.timestamp))
    spans: List[Dict[str, Any]] = []
    cur_label = _normalize_label(ordered[0].section)
    cur_start = float(ordered[0].timestamp)
    prev_t = cur_start
    for b in ordered[1:]:
        lab = _normalize_label(b.section)
        t = float(b.timestamp)
        if lab != cur_label:
            spans.append(
                {
                    "label": cur_label,
                    "start": round(cur_start, 3),
                    "end": round(t, 3),
                }
            )
            cur_label = lab
            cur_start = t
        prev_t = t
    end = max(prev_t + 0.5, cur_start + 0.5)
    spans.append({"label": cur_label, "start": round(cur_start, 3), "end": round(end, 3)})
    return spans


def detect_beats_with_structure(file_path: str | Path) -> dict:
    """
    Extension entry: run existing ``detect_beats``, then attach ``sections``.

    Does not modify the beat-tracking algorithm inside ``detect_beats``.
    """
    result = detect_beats(file_path)
    structure = detect_music_structure(file_path, beat_result=result)
    result = dict(result)
    result["sections"] = list(structure.get("sections") or [])
    result["structure_source"] = structure.get("source")
    return result


# ── Internals ─────────────────────────────────────────────────


def _structure_payload(
    path: Path,
    duration: float,
    bpm: float,
    sections: List[Dict[str, Any]],
    *,
    source: str,
) -> dict:
    cleaned = _normalized_sections(sections, duration)
    return {
        "file_path": str(path),
        "duration": round(float(duration), 3),
        "bpm": round(float(bpm), 2),
        "sections": cleaned,
        "section_count": len(cleaned),
        "source": source,
    }


def _normalize(arr: np.ndarray) -> np.ndarray:
    a = np.asarray(arr, dtype=float)
    lo, hi = float(np.min(a)), float(np.max(a))
    if hi - lo < 1e-9:
        return np.zeros_like(a)
    return (a - lo) / (hi - lo)


def _moving_average(arr: np.ndarray, win: int) -> np.ndarray:
    win = max(1, int(win))
    if win == 1 or len(arr) < win:
        return arr
    kernel = np.ones(win, dtype=float) / win
    return np.convolve(arr, kernel, mode="same")


def _normalize_label(label: str) -> str:
    key = (label or "verse").strip().lower().replace("_", "-").replace(" ", "-")
    aliases = {
        "prechorus": "pre-chorus",
        "pre-chorus": "pre-chorus",
        "prechoral": "pre-chorus",
        "instrumental": "bridge",
    }
    key = aliases.get(key, key)
    if key not in SECTION_LABELS:
        return "verse"
    return key


def _normalized_sections(
    sections: Sequence[Dict[str, Any]],
    duration: float,
) -> List[Dict[str, Any]]:
    if not sections:
        dur = max(1.0, float(duration or 1.0))
        return [{"label": "verse", "start": 0.0, "end": round(dur, 3)}]

    cleaned: List[Dict[str, Any]] = []
    for sec in sections:
        start = max(0.0, float(sec.get("start", 0.0) or 0.0))
        end = max(start + 0.05, float(sec.get("end", start) or start))
        if duration > 0:
            end = min(end, duration)
        cleaned.append(
            {
                "label": _normalize_label(str(sec.get("label") or "verse")),
                "start": round(start, 3),
                "end": round(end, 3),
            }
        )
    cleaned.sort(key=lambda s: s["start"])
    # Snap chain continuity
    if cleaned:
        cleaned[0]["start"] = 0.0
        if duration > 0:
            cleaned[-1]["end"] = round(float(duration), 3)
        for i in range(1, len(cleaned)):
            cleaned[i]["start"] = cleaned[i - 1]["end"]
            if cleaned[i]["end"] < cleaned[i]["start"] + 0.05:
                cleaned[i]["end"] = round(cleaned[i]["start"] + 0.05, 3)
        if duration > 0:
            cleaned[-1]["end"] = round(float(duration), 3)
    return cleaned


def _pick_boundaries(
    times: np.ndarray,
    novelty: np.ndarray,
    duration: float,
    *,
    bpm: float,
) -> List[float]:
    """Select section boundary times from novelty peaks."""
    # Target ~1 section per 12–18s, clamped
    target = int(max(4, min(10, round(duration / 14.0) + 1)))
    min_len = max(3.5, min(10.0, 60.0 / max(bpm, 60.0) * 4.0))  # ~4 bars-ish

    # Peak pick
    thr = float(np.percentile(novelty, 70))
    candidates: List[Tuple[float, float]] = []
    for i in range(2, len(novelty) - 2):
        if novelty[i] >= thr and novelty[i] >= novelty[i - 1] and novelty[i] >= novelty[i + 1]:
            candidates.append((float(novelty[i]), float(times[i])))
    candidates.sort(reverse=True)

    bounds = [0.0]
    for _score, t in candidates:
        if t < min_len or t > duration - min_len:
            continue
        if all(abs(t - b) >= min_len for b in bounds):
            bounds.append(t)
        if len(bounds) >= target:
            break
    bounds.append(float(duration))
    bounds = sorted(set(round(b, 3) for b in bounds))
    # Ensure first/last
    if bounds[0] > 0:
        bounds = [0.0] + bounds
    if bounds[-1] < duration - 0.05:
        bounds.append(round(duration, 3))
    return bounds


def _segments_from_boundaries(
    boundaries: Sequence[float],
    duration: float,
) -> List[Tuple[float, float]]:
    segs: List[Tuple[float, float]] = []
    b = list(boundaries)
    if not b or b[0] != 0.0:
        b = [0.0] + b
    if b[-1] < duration:
        b.append(float(duration))
    for i in range(len(b) - 1):
        start, end = float(b[i]), float(b[i + 1])
        if end - start >= 0.5:
            segs.append((start, end))
    return segs or [(0.0, max(1.0, float(duration)))]


def _segment_stats(
    start: float,
    end: float,
    times: np.ndarray,
    rms_n: np.ndarray,
    onset_n: np.ndarray,
) -> Tuple[float, float]:
    mask = (times >= start) & (times < end)
    if not np.any(mask):
        # nearest frame
        idx = int(np.argmin(np.abs(times - (start + end) * 0.5)))
        return float(rms_n[idx]), float(onset_n[idx])
    return float(np.mean(rms_n[mask])), float(np.mean(onset_n[mask]))


def _label_segments(
    segments: List[Tuple[float, float]],
    times: np.ndarray,
    rms_n: np.ndarray,
    onset_n: np.ndarray,
    duration: float,
) -> List[Dict[str, Any]]:
    stats = [
        (*seg, *_segment_stats(seg[0], seg[1], times, rms_n, onset_n))
        for seg in segments
    ]
    # (start, end, energy, onset)
    n = len(stats)
    labels = ["verse"] * n
    if n == 0:
        return []
    labels[0] = "intro"
    labels[-1] = "outro"

    if n == 1:
        labels[0] = "verse"
        return [{"label": labels[0], "start": stats[0][0], "end": stats[0][1]}]

    if n == 2:
        labels = ["intro", "outro"]
    elif n >= 3:
        mid_idx = list(range(1, n - 1))
        # Peak energy in middle → chorus / drop
        peak = max(mid_idx, key=lambda i: stats[i][2] + 0.25 * stats[i][3])
        peak_e = stats[peak][2]
        prev_e = stats[peak - 1][2] if peak > 0 else peak_e
        jump = peak_e - prev_e
        labels[peak] = "drop" if jump >= 0.18 and stats[peak][3] >= 0.45 else "chorus"

        # Rising segment before peak → pre-chorus
        if peak - 1 >= 1 and labels[peak - 1] not in ("intro", "outro"):
            if stats[peak - 1][2] < peak_e:
                labels[peak - 1] = "pre-chorus"

        # Softest remaining mid → bridge
        remaining = [i for i in mid_idx if labels[i] == "verse"]
        if remaining:
            soft = min(remaining, key=lambda i: stats[i][2])
            # Prefer bridge after first chorus-like section
            chorus_like = [i for i, lab in enumerate(labels) if lab in ("chorus", "drop")]
            if chorus_like and soft > chorus_like[0]:
                labels[soft] = "bridge"
            elif len(remaining) >= 2 and stats[soft][2] < 0.45:
                labels[soft] = "bridge"

        # Second high-energy mid still verse → promote to chorus if strong
        for i in mid_idx:
            if labels[i] != "verse":
                continue
            if stats[i][2] >= peak_e * 0.92 and stats[i][3] >= 0.4:
                labels[i] = "chorus"

    out: List[Dict[str, Any]] = []
    for i, (start, end, _e, _o) in enumerate(stats):
        out.append({"label": labels[i], "start": float(start), "end": float(end)})

    # Guarantee at least one chorus-like when long enough
    if duration >= 45 and not any(s["label"] in ("chorus", "drop") for s in out):
        mid = out[len(out) // 2]
        if mid["label"] not in ("intro", "outro"):
            mid["label"] = "chorus"
    return out


def _fallback_sections_from_beats(
    timestamps: Sequence[float],
    strengths: Sequence[float],
    duration: float,
) -> List[Dict[str, Any]]:
    """When audio features fail — derive coarse structure from beat strengths."""
    dur = float(duration or 0.0)
    if dur <= 0 and timestamps:
        dur = float(timestamps[-1]) + 2.0
    if dur <= 0:
        return [{"label": "verse", "start": 0.0, "end": 1.0}]

    # Energy curve from beat strengths
    if not timestamps:
        return _heuristic_progress_sections(dur)

    ts = [float(t) for t in timestamps]
    st = [
        float(strengths[i]) if i < len(strengths) else 1.0 for i in range(len(ts))
    ]
    # Bin into ~8 windows
    bins = max(4, min(8, int(dur / 12.0) + 2))
    edges = np.linspace(0.0, dur, bins + 1)
    seg_stats: List[Tuple[float, float, float]] = []
    for i in range(bins):
        start, end = float(edges[i]), float(edges[i + 1])
        vals = [st[j] for j, t in enumerate(ts) if start <= t < end]
        energy = float(np.mean(vals)) if vals else 1.0
        seg_stats.append((start, end, energy))

    times = np.array([(a + b) * 0.5 for a, b, _ in seg_stats], dtype=float)
    rms = _normalize(np.array([e for _, _, e in seg_stats], dtype=float))
    onset = rms.copy()
    segments = [(a, b) for a, b, _ in seg_stats]
    return _label_segments(segments, times, rms, onset, dur)


def _heuristic_progress_sections(duration: float) -> List[Dict[str, Any]]:
    """Last-resort template with all required labels when possible."""
    dur = max(8.0, float(duration))
    # Fractions covering all seven labels
    cuts = [0.0, 0.08, 0.28, 0.38, 0.55, 0.68, 0.82, 1.0]
    labels = ["intro", "verse", "pre-chorus", "chorus", "bridge", "drop", "outro"]
    out = []
    for i, lab in enumerate(labels):
        out.append(
            {
                "label": lab,
                "start": round(cuts[i] * dur, 3),
                "end": round(cuts[i + 1] * dur, 3),
            }
        )
    return out
