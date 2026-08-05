"""Duration-band classification — single implementation for all history paths."""

from __future__ import annotations


def duration_band(seconds: float) -> str:
    """Classify clip duration into short | medium | long.

    Thresholds must stay identical across EditHistory and HistoryManager.
    """
    if seconds < 1.6:
        return "short"
    if seconds < 3.2:
        return "medium"
    return "long"
