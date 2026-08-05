"""
Shared Decision Engine primitives (Phase 9).

Import leaf modules directly when possible
(``shared.bands``, ``shared.catalogs``, …) to avoid circular imports with
``history`` / ``history_manager``.
"""

from __future__ import annotations

from app.services.decision_engine.shared.bands import duration_band
from app.services.decision_engine.shared.catalogs import TRANSITION_CATALOG
from app.services.decision_engine.shared.style_ids import (
    COMMON_STYLE_ALIASES,
    normalize_style_key,
)
from app.services.decision_engine.shared.tokens import (
    AGGRESSIVE_FX,
    ENERGY_MOTIONS,
    SOFT_MOTIONS,
)

__all__ = [
    "AGGRESSIVE_FX",
    "COMMON_STYLE_ALIASES",
    "ENERGY_MOTIONS",
    "SOFT_MOTIONS",
    "TRANSITION_CATALOG",
    "duration_band",
    "normalize_style_key",
]


def __getattr__(name: str):
    # Lazy: HistoryView imports EditHistory / HistoryManager
    if name == "HistoryView":
        from app.services.decision_engine.shared.history_view import HistoryView

        return HistoryView
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
