"""Anti-repetition history — soft bias + hard vetoes."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, Iterable, List, Optional, Sequence, Set

# Single implementation — re-exported for backward compatibility.
from app.services.decision_engine.shared.bands import duration_band


@dataclass
class DecisionRecord:
    transition_name: str
    transition_category: str
    motion: str
    effects: List[str]
    duration_band: str  # short|medium|long
    playback_speed: float = 1.0


@dataclass
class EditHistory:
    window: int = 8
    records: Deque[DecisionRecord] = field(default_factory=deque)

    def push(self, record: DecisionRecord) -> None:
        self.records.append(record)
        while len(self.records) > self.window:
            self.records.popleft()

    def recent_motions(self, n: int = 4) -> List[str]:
        return [r.motion for r in list(self.records)[-n:]]

    def recent_transitions(self, n: int = 4) -> List[str]:
        return [r.transition_name for r in list(self.records)[-n:]]

    def recent_effects(self, n: int = 4) -> List[str]:
        out: List[str] = []
        for r in list(self.records)[-n:]:
            out.extend(r.effects)
        return out

    def consecutive_transition_streak(self) -> int:
        if not self.records:
            return 0
        last = self.records[-1].transition_name
        streak = 0
        for r in reversed(self.records):
            if r.transition_name == last:
                streak += 1
            else:
                break
        return streak

    def consecutive_duration_band_streak(self) -> int:
        if not self.records:
            return 0
        last = self.records[-1].duration_band
        streak = 0
        for r in reversed(self.records):
            if r.duration_band == last:
                streak += 1
            else:
                break
        return streak

    def effect_fraction(self, effect: str) -> float:
        if not self.records:
            return 0.0
        hits = sum(1 for r in self.records if effect in r.effects)
        return hits / max(1, len(self.records))


def filter_motions(candidates: Sequence[str], history: EditHistory) -> List[str]:
    recent = history.recent_motions(2)
    last = recent[-1] if recent else None
    out = [m for m in candidates if m != last]
    # Avoid same motion >2 of last 4
    counts: Dict[str, int] = {}
    for m in history.recent_motions(4):
        counts[m] = counts.get(m, 0) + 1
    out = [m for m in out if counts.get(m, 0) < 2]
    return out or list(candidates)


def filter_transitions(
    candidates: Sequence[tuple],  # (category, name, dur)
    history: EditHistory,
) -> List[tuple]:
    last_name = history.records[-1].transition_name if history.records else None
    streak = history.consecutive_transition_streak()
    out = []
    for item in candidates:
        name = item[1]
        if last_name and name == last_name and streak >= 2:
            continue
        out.append(item)
    return out or list(candidates)


def filter_effects(
    candidates: Sequence[str],
    history: EditHistory,
    caps: Dict[str, float],
) -> List[str]:
    recent = set(history.recent_effects(4))
    out: List[str] = []
    for fx in candidates:
        if fx in ("", "none"):
            out.append(fx)
            continue
        if fx in recent and fx not in ("none",):
            continue
        cap = caps.get(fx)
        if cap is not None and history.effect_fraction(fx) >= cap:
            continue
        out.append(fx)
    return out or [c for c in candidates if c == "none"] or list(candidates)


def weighted_choice(items: Sequence[str], weights: Sequence[float], rng) -> str:
    if not items:
        raise ValueError("weighted_choice: empty items")
    total = sum(max(0.0, w) for w in weights) or 1.0
    r = rng.random() * total
    acc = 0.0
    for item, w in zip(items, weights):
        acc += max(0.0, w)
        if r <= acc:
            return item
    return items[-1]
