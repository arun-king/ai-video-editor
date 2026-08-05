"""Legal palettes used when expanding edit candidates from a Style Profile.

Transition catalog is owned by ``decision_engine.shared.catalogs`` (Phase 9)
and re-exported here so CandidateGenerator imports stay stable.
"""

from __future__ import annotations

from app.services.decision_engine.shared.catalogs import TRANSITION_CATALOG

# Speeds allowed when a profile lists slow_mo in effect_caps
SPEED_REALTIME = 1.0
# Noticeable slow-mo (was 0.85 — too subtle to read on screen)
SPEED_SLOW_MO = 0.62

__all__ = [
    "TRANSITION_CATALOG",
    "SPEED_REALTIME",
    "SPEED_SLOW_MO",
]
