"""
History Manager package.

Tracks recent creative decisions so scorers and Anti-Repetition can
query variety signals. Does not make editing decisions.

Distinct from the flat ``decision_engine.history`` compat module used by
the current runtime ``plan_edit`` path.
"""

from __future__ import annotations

from app.services.decision_engine.history_manager.manager import (
    DEFAULT_TIME_WINDOW_SEC,
    DEFAULT_TOKEN_WINDOW,
    HistoryManager,
)
from app.services.decision_engine.history_manager.records import HistoryRecord

__all__ = [
    "DEFAULT_TIME_WINDOW_SEC",
    "DEFAULT_TOKEN_WINDOW",
    "HistoryManager",
    "HistoryRecord",
]
