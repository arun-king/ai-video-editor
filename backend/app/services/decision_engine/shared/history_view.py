"""Unified history query surface for EditHistory and HistoryManager.

Single adapter used by Anti-Repetition (and available to other consumers)
so duck-typing is not forked across packages.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple, Union

from app.services.decision_engine.history import EditHistory
from app.services.decision_engine.history_manager.manager import HistoryManager


class HistoryView:
    """Normalize HistoryManager and legacy EditHistory to one query surface."""

    def __init__(self, history: Union[HistoryManager, EditHistory, Any]) -> None:
        self._h = history

    def size(self) -> int:
        if isinstance(self._h, HistoryManager):
            return self._h.size
        if isinstance(self._h, EditHistory):
            return len(self._h.records)
        return 0

    def recent_transitions(self, n: int = 20) -> List[str]:
        if isinstance(self._h, HistoryManager):
            return self._h.recent_transitions(n)
        if isinstance(self._h, EditHistory):
            return self._h.recent_transitions(n)
        return []

    def recent_motions(self, n: int = 20) -> List[str]:
        if isinstance(self._h, HistoryManager):
            return self._h.recent_motions(n)
        if isinstance(self._h, EditHistory):
            return self._h.recent_motions(n)
        return []

    def recent_effects(self, n: int = 20) -> List[str]:
        if isinstance(self._h, HistoryManager):
            return self._h.recent_effects(n)
        if isinstance(self._h, EditHistory):
            return self._h.recent_effects(n)
        return []

    def recent_effect_stacks(self, n: int = 8) -> List[List[str]]:
        if isinstance(self._h, HistoryManager):
            return [list(r.effects) for r in self._h.recent_records(n)]
        if isinstance(self._h, EditHistory):
            return [list(r.effects) for r in list(self._h.records)[-n:]]
        return []

    def duration_band_streak(self) -> int:
        if isinstance(self._h, HistoryManager):
            return self._h.consecutive_duration_band_streak()
        if isinstance(self._h, EditHistory):
            return self._h.consecutive_duration_band_streak()
        return 0

    def last_duration_band(self) -> Optional[str]:
        if isinstance(self._h, HistoryManager):
            last = self._h.last_record()
            return last.duration_band if last else None
        if isinstance(self._h, EditHistory) and self._h.records:
            return self._h.records[-1].duration_band
        return None

    def average_duration(self) -> float:
        if isinstance(self._h, HistoryManager):
            return self._h.average_clip_duration()
        if isinstance(self._h, EditHistory) and self._h.records:
            # EditHistory has bands only — approximate from band midpoints
            mids = {"short": 1.2, "medium": 2.4, "long": 4.0}
            vals = [mids.get(r.duration_band, 2.4) for r in self._h.records]
            return sum(vals) / len(vals)
        return 0.0

    def transition_distribution(self) -> Dict[str, float]:
        if isinstance(self._h, HistoryManager):
            return self._h.transition_distribution()
        if isinstance(self._h, EditHistory) and self._h.records:
            names = [r.transition_name for r in self._h.records]
            return HistoryManager._normalize_counts(names)
        return {}

    def motion_distribution(self) -> Dict[str, float]:
        if isinstance(self._h, HistoryManager):
            return self._h.motion_distribution()
        if isinstance(self._h, EditHistory) and self._h.records:
            names = [r.motion for r in self._h.records]
            return HistoryManager._normalize_counts(names)
        return {}

    def effect_density(self) -> float:
        if isinstance(self._h, HistoryManager):
            return self._h.effect_density()
        if isinstance(self._h, EditHistory) and self._h.records:
            return sum(len(r.effects) for r in self._h.records) / len(self._h.records)
        return 0.0

    def effect_fraction(self, effect: str) -> float:
        if isinstance(self._h, HistoryManager):
            return self._h.effect_fraction(effect)
        if isinstance(self._h, EditHistory):
            return self._h.effect_fraction(effect)
        return 0.0

    def last_record_tokens(
        self,
    ) -> Optional[Tuple[str, str, List[str], str]]:
        if isinstance(self._h, HistoryManager):
            last = self._h.last_record()
            if not last:
                return None
            return last.transition, last.motion, list(last.effects), last.duration_band
        if isinstance(self._h, EditHistory) and self._h.records:
            last = self._h.records[-1]
            return last.transition_name, last.motion, list(last.effects), last.duration_band
        return None


# Back-compat alias for older anti-repetition imports / tests
_HistoryView = HistoryView
