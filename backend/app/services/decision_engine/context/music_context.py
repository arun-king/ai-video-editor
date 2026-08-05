"""
Music Context — read-only musical world for the current edit.

Thin adapter over Analysis / ``music_structure_service`` helpers.
Does not choose transitions, motions, effects, durations, or grades.
"""

from __future__ import annotations

from typing import Any, List, Optional, Sequence


class MusicContext:
    """Immutable-facing music state queried at a timeline time ``t``."""

    def __init__(
        self,
        *,
        bpm: float = 0.0,
        duration: float = 0.0,
        music_start: float = 0.0,
        beats: Sequence[Any] = (),
        sections: Sequence[Any] = (),
    ) -> None:
        self.bpm = bpm
        self.duration = duration
        self.music_start = music_start
        self.beats = list(beats)
        self.sections = list(sections)

    def section_at(self, t: float) -> str:
        """Return the music section label at song-relative time ``t``."""
        from app.services.music_structure_service import section_at_time

        spans = self._section_spans()
        if spans:
            label = section_at_time(spans, float(t))
            if label:
                return str(label)
        # Fall back to nearest Beat.section when spans unavailable
        beat = self._nearest_beat(t)
        if beat is not None:
            return str(getattr(beat, "section", None) or "verse")
        return "verse"

    def beat_strength_at(self, t: float) -> float:
        """Return nearest-beat strength at song-relative time ``t``."""
        beat = self._nearest_beat(t)
        if beat is None:
            return 0.0
        return float(getattr(beat, "strength", 0.0) or 0.0)

    def near_phrase_boundary(self, t: float, *, window_sec: float = 0.35) -> bool:
        """Whether ``t`` is near a musically meaningful phrase boundary."""
        spans = self._section_spans()
        if not spans:
            return False
        t = float(t)
        for sec in spans:
            start = float(sec.get("start", 0.0) or 0.0)
            end = float(sec.get("end", 0.0) or 0.0)
            if abs(t - start) <= window_sec or abs(t - end) <= window_sec:
                return True
        return False

    def next_beat_after(self, t: float) -> Optional[float]:
        """Return the next beat timestamp at or after ``t``, if any."""
        t = float(t)
        best: Optional[float] = None
        for beat in self.beats:
            ts = float(getattr(beat, "timestamp", getattr(beat, "time", -1.0)) or -1.0)
            if ts < 0:
                continue
            if ts + 1e-9 >= t and (best is None or ts < best):
                best = ts
        return best

    def _section_spans(self) -> List[dict]:
        if self.sections:
            return [dict(s) if not isinstance(s, dict) else s for s in self.sections]
        if not self.beats:
            return []
        try:
            from app.services.music_structure_service import structure_spans_from_beats

            return list(structure_spans_from_beats(self.beats) or [])
        except Exception:
            return []

    def _nearest_beat(self, t: float) -> Any:
        if not self.beats:
            return None
        t = float(t)
        best = None
        best_dist = None
        for beat in self.beats:
            ts = float(getattr(beat, "timestamp", getattr(beat, "time", -1.0)) or -1.0)
            if ts < 0:
                continue
            dist = abs(ts - t)
            if best_dist is None or dist < best_dist:
                best_dist = dist
                best = beat
        return best
