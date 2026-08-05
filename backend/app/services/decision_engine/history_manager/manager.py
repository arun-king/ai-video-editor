"""
History Manager — queryable memory of recent committed edit decisions.

Responsibility
--------------
Track recent creative grammar so scorers and Anti-Repetition can read
variety signals:

- Last 20 transitions
- Last 20 motions
- Last 20 effects
- Last 20 color grades
- Last 10 seconds of editing decisions
- Average clip duration
- Transition distribution
- Effect density

This module only records and answers queries. It never scores candidates,
never selects looks, and never builds a Timeline Plan.
"""

from __future__ import annotations

from collections import Counter, deque
from typing import Deque, Dict, Iterable, List, Optional, Sequence, Union

from app.services.decision_engine.history_manager.records import HistoryRecord

DEFAULT_TOKEN_WINDOW = 20
DEFAULT_TIME_WINDOW_SEC = 10.0


class HistoryManager:
    """Sliding-window memory of committed edit decisions (query only)."""

    def __init__(
        self,
        *,
        token_window: int = DEFAULT_TOKEN_WINDOW,
        time_window_sec: float = DEFAULT_TIME_WINDOW_SEC,
    ) -> None:
        if token_window < 1:
            raise ValueError("token_window must be >= 1")
        if time_window_sec <= 0:
            raise ValueError("time_window_sec must be > 0")
        self.token_window = int(token_window)
        self.time_window_sec = float(time_window_sec)
        self._records: Deque[HistoryRecord] = deque()

    # ── Mutation (record only — no decisions) ───────────────────

    def push(self, record: Union[HistoryRecord, Dict]) -> None:
        """Append a committed decision and trim token / time windows."""
        item = record if isinstance(record, HistoryRecord) else HistoryRecord.model_validate(record)
        self._records.append(item)
        self._trim()

    def record(
        self,
        *,
        transition: str,
        motion: str,
        effects: Optional[Sequence[str]] = None,
        color_grade: str = "none",
        duration: float,
        speed: float = 1.0,
        timeline_start: float = 0.0,
        clip_id: str = "",
        story_section: str = "",
        music_section: str = "",
    ) -> HistoryRecord:
        """Convenience writer for a committed clip decision."""
        item = HistoryRecord(
            clip_id=clip_id,
            timeline_start=timeline_start,
            timeline_end=timeline_start + float(duration),
            transition=str(transition),
            motion=str(motion),
            effects=list(effects or []),
            color_grade=str(color_grade or "none"),
            duration=float(duration),
            speed=float(speed),
            story_section=story_section,
            music_section=music_section,
        )
        self.push(item)
        return item

    def clear(self) -> None:
        """Drop all stored history."""
        self._records.clear()

    # ── Recent token queries (last N, default 20) ───────────────

    def recent_transitions(self, n: int = DEFAULT_TOKEN_WINDOW) -> List[str]:
        """Return the last ``n`` transition names (oldest → newest)."""
        return [r.transition for r in self._tail_records(n)]

    def recent_motions(self, n: int = DEFAULT_TOKEN_WINDOW) -> List[str]:
        """Return the last ``n`` motion tokens (oldest → newest)."""
        return [r.motion for r in self._tail_records(n)]

    def recent_effects(self, n: int = DEFAULT_TOKEN_WINDOW) -> List[str]:
        """Return effect tokens from the last ``n`` decisions (flattened)."""
        out: List[str] = []
        for record in self._tail_records(n):
            out.extend(record.effects)
        return out

    def recent_color_grades(self, n: int = DEFAULT_TOKEN_WINDOW) -> List[str]:
        """Return the last ``n`` color-grade look tokens."""
        return [r.color_grade for r in self._tail_records(n)]

    def recent_records(self, n: int = DEFAULT_TOKEN_WINDOW) -> List[HistoryRecord]:
        """Return the last ``n`` full history records."""
        return list(self._tail_records(n))

    # ── Time-window queries (last 10 seconds by default) ────────

    def decisions_in_last_seconds(
        self,
        seconds: Optional[float] = None,
    ) -> List[HistoryRecord]:
        """Return decisions whose timeline span intersects the last ``seconds``.

        Uses the newest record's ``timeline_end`` as "now" on the edit timeline.
        """
        window = self.time_window_sec if seconds is None else float(seconds)
        if not self._records:
            return []
        now = max(r.timeline_end for r in self._records)
        start = max(0.0, now - window)
        return [
            r
            for r in self._records
            if r.timeline_end > start and r.timeline_start < now + 1e-9
        ]

    def last_10_seconds(self) -> List[HistoryRecord]:
        """Alias for decisions in the configured 10-second window."""
        return self.decisions_in_last_seconds(self.time_window_sec)

    # ── Aggregate queries ───────────────────────────────────────

    def average_clip_duration(self, n: Optional[int] = None) -> float:
        """Average duration of recent clips (all stored, or last ``n``)."""
        records = list(self._records) if n is None else list(self._tail_records(n))
        if not records:
            return 0.0
        return sum(r.duration for r in records) / len(records)

    def transition_distribution(self, n: Optional[int] = None) -> Dict[str, float]:
        """Fraction of recent transitions by name (sums to 1.0 when non-empty)."""
        names = (
            [r.transition for r in self._records]
            if n is None
            else self.recent_transitions(n)
        )
        return self._normalize_counts(names)

    def effect_density(self, n: Optional[int] = None) -> float:
        """Mean number of effects per clip over recent decisions."""
        records = list(self._records) if n is None else list(self._tail_records(n))
        if not records:
            return 0.0
        return sum(len(r.effects) for r in records) / len(records)

    def effect_distribution(self, n: Optional[int] = None) -> Dict[str, float]:
        """Fraction of effect-token occurrences by name among recent clips."""
        if n is None:
            tokens: List[str] = []
            for record in self._records:
                tokens.extend(record.effects)
        else:
            tokens = self.recent_effects(n)
        return self._normalize_counts(tokens)

    def motion_distribution(self, n: Optional[int] = None) -> Dict[str, float]:
        """Fraction of recent motions by name."""
        names = (
            [r.motion for r in self._records]
            if n is None
            else self.recent_motions(n)
        )
        return self._normalize_counts(names)

    def color_grade_distribution(self, n: Optional[int] = None) -> Dict[str, float]:
        """Fraction of recent color-grade looks by name."""
        names = (
            [r.color_grade for r in self._records]
            if n is None
            else self.recent_color_grades(n)
        )
        return self._normalize_counts(names)

    # ── Streak / fraction helpers (for scorers) ─────────────────

    def consecutive_transition_streak(self) -> int:
        """Length of the trailing run of identical transition names."""
        return self._trailing_streak(r.transition for r in self._records)

    def consecutive_motion_streak(self) -> int:
        """Length of the trailing run of identical motion tokens."""
        return self._trailing_streak(r.motion for r in self._records)

    def consecutive_duration_band_streak(self) -> int:
        """Length of the trailing run of identical duration bands."""
        return self._trailing_streak(r.duration_band for r in self._records)

    def effect_fraction(self, effect: str, n: Optional[int] = None) -> float:
        """Fraction of recent clips that include ``effect``."""
        token = str(effect or "").strip().lower()
        records = list(self._records) if n is None else list(self._tail_records(n))
        if not records or not token:
            return 0.0
        hits = sum(1 for r in records if token in r.effects)
        return hits / len(records)

    def last_transition(self) -> Optional[str]:
        return self._records[-1].transition if self._records else None

    def last_motion(self) -> Optional[str]:
        return self._records[-1].motion if self._records else None

    def last_color_grade(self) -> Optional[str]:
        return self._records[-1].color_grade if self._records else None

    def last_record(self) -> Optional[HistoryRecord]:
        return self._records[-1] if self._records else None

    @property
    def size(self) -> int:
        return len(self._records)

    def snapshot(self) -> Dict[str, object]:
        """Serializable summary for traces / debugging (no decisions)."""
        return {
            "size": self.size,
            "token_window": self.token_window,
            "time_window_sec": self.time_window_sec,
            "recent_transitions": self.recent_transitions(20),
            "recent_motions": self.recent_motions(20),
            "recent_effects": self.recent_effects(20),
            "recent_color_grades": self.recent_color_grades(20),
            "last_10_seconds_count": len(self.last_10_seconds()),
            "average_clip_duration": round(self.average_clip_duration(), 4),
            "transition_distribution": self.transition_distribution(),
            "effect_density": round(self.effect_density(), 4),
        }

    # ── Internals ───────────────────────────────────────────────

    def _tail_records(self, n: int) -> Sequence[HistoryRecord]:
        if n <= 0 or not self._records:
            return []
        items = list(self._records)
        return items[-min(n, len(items)) :]

    def _trim(self) -> None:
        """Keep at most ``token_window`` records. Time window is query-only."""
        while len(self._records) > self.token_window:
            self._records.popleft()

    @staticmethod
    def _trailing_streak(values: Iterable[str]) -> int:
        seq = list(values)
        if not seq:
            return 0
        last = seq[-1]
        streak = 0
        for value in reversed(seq):
            if value == last:
                streak += 1
            else:
                break
        return streak

    @staticmethod
    def _normalize_counts(values: Sequence[str]) -> Dict[str, float]:
        if not values:
            return {}
        counts = Counter(values)
        total = float(sum(counts.values())) or 1.0
        return {key: round(count / total, 4) for key, count in sorted(counts.items())}
