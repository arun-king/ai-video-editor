"""
Chronological story arc — order phases by detected wedding events in footage time.

Uses source media timestamps (``source_start`` / ``source_end``) on clip analyses,
not output timeline placement. Blends with style ``arc_shares`` when confidence
is low so behavior stays stable on weak event detection.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Optional, Sequence, Tuple

from app.services.decision_engine.models import ClipAnalysis

# Narrative phase order for inserting missing style phases
PHASE_CHRONO_ORDER: Tuple[str, ...] = (
    "opening",
    "intro",
    "prep",
    "ceremony",
    "emotional",
    "celebration",
    "dance",
    "highlights",
    "ending",
)

_PHASE_RANK = {p: i for i, p in enumerate(PHASE_CHRONO_ORDER)}


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(x)))


def _footage_midpoint(analysis: ClipAnalysis) -> float:
    return float(analysis.source_start) + float(analysis.duration) * 0.5


def _phase_from_analysis(analysis: ClipAnalysis) -> Optional[str]:
    we = getattr(analysis, "wedding_event", None)
    if we is None:
        return None
    et = str(getattr(we, "event_type", "") or "").lower()
    if not et or et == "general":
        return None
    conf = _clamp(float(getattr(we, "confidence", 0.0) or 0.0))
    if conf < 0.32:
        return None
    phase = str(getattr(we, "story_phase", "") or "").strip().lower()
    return phase if phase else None


def _clip_weight(analysis: ClipAnalysis) -> float:
    we = getattr(analysis, "wedding_event", None)
    if we is None:
        return 0.0
    conf = _clamp(float(getattr(we, "confidence", 0.0) or 0.0))
    imp = _clamp(float(getattr(we, "importance", 0.0) or 0.0))
    return conf * (0.5 + 0.5 * imp)


def chronology_confidence(analyses: Sequence[ClipAnalysis]) -> float:
    """0–1 confidence that footage has enough event signal for chronological arc."""
    if not analyses:
        return 0.0
    weighted = 0.0
    total_dur = 0.0
    event_clips = 0
    for a in analyses:
        dur = max(0.05, float(a.duration))
        total_dur += dur
        phase = _phase_from_analysis(a)
        if phase:
            event_clips += 1
            weighted += dur * _clip_weight(a)
    if event_clips < 2 or total_dur <= 0:
        return 0.0
    coverage = weighted / total_dur
    clip_ratio = event_clips / len(analyses)
    return _clamp(0.55 * coverage + 0.45 * clip_ratio)


def footage_phase_shares(analyses: Sequence[ClipAnalysis]) -> Tuple[Dict[str, float], List[str]]:
    """
    Compute phase shares and chronological phase order from footage timestamps.

    Returns (shares dict summing to ~1, ordered phase ids by first appearance in footage).
    """
    if not analyses:
        return {}, []

    phase_dur: Dict[str, float] = defaultdict(float)
    phase_weighted_dur: Dict[str, float] = defaultdict(float)
    phase_first_t: Dict[str, float] = {}

    for a in analyses:
        phase = _phase_from_analysis(a)
        if not phase:
            continue
        dur = max(0.05, float(a.duration))
        w = _clip_weight(a) or 0.35
        phase_dur[phase] += dur
        phase_weighted_dur[phase] += dur * w
        mid = _footage_midpoint(a)
        if phase not in phase_first_t or mid < phase_first_t[phase]:
            phase_first_t[phase] = mid

    if not phase_dur:
        return {}, []

    ordered = sorted(phase_first_t.keys(), key=lambda p: phase_first_t[p])
    total = sum(phase_weighted_dur.values()) or sum(phase_dur.values()) or 1.0
    shares = {p: phase_weighted_dur[p] / total for p in ordered}
    return shares, ordered


def blend_arc_shares(
    style_shares: Dict[str, float],
    footage_shares: Dict[str, float],
    *,
    confidence: float,
) -> Dict[str, float]:
    """Blend style arc with footage-derived shares; confidence controls mix."""
    alpha = _clamp(confidence)
    if alpha <= 0.05 or not footage_shares:
        return dict(style_shares)

    keys = set(style_shares) | set(footage_shares)
    blended: Dict[str, float] = {}
    for key in keys:
        style_val = float(style_shares.get(key, 0.0) or 0.0)
        foot_val = float(footage_shares.get(key, 0.0) or 0.0)
        blended[key] = (1.0 - alpha) * style_val + alpha * foot_val

    total = sum(blended.values()) or 1.0
    return {k: v / total for k, v in blended.items()}


def order_phases_chronologically(
    shares: Dict[str, float],
    footage_order: Sequence[str],
    *,
    min_share: float = 0.04,
) -> List[str]:
    """
    Order phases for ``StoryPlan.phases`` and ``assign_phase_for_time``.

    Footage order wins for detected phases; remaining style phases insert by
    canonical rank when they still have meaningful share.
    """
    ordered: List[str] = []
    seen = set()

    for phase in footage_order:
        if phase in shares and shares[phase] >= min_share * 0.5:
            if phase not in seen:
                ordered.append(phase)
                seen.add(phase)

    extras = [
        p
        for p in PHASE_CHRONO_ORDER
        if p in shares and p not in seen and shares[p] >= min_share
    ]
    for phase in extras:
        ordered.append(phase)
        seen.add(phase)

    # Any leftover keys (custom / future phases)
    for phase in sorted(
        (p for p in shares if p not in seen and shares[p] >= min_share),
        key=lambda p: _PHASE_RANK.get(p, 99),
    ):
        ordered.append(phase)
        seen.add(phase)

    if not ordered:
        return sorted(shares.keys(), key=lambda p: _PHASE_RANK.get(p, 99))
    return ordered


def chronology_mode(confidence: float) -> str:
    if confidence >= 0.55:
        return "footage"
    if confidence >= 0.25:
        return "blended"
    return "style"
