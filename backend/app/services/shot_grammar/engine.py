"""
Shot Grammar Engine — action/reaction pairing via candidate score adjustments.

Never hardcodes transitions; nudges scores when previous→current event pairs
match cinematic sequencing rules.
"""

from __future__ import annotations

from typing import Any, List, Optional, Sequence, Set

from app.services.shot_grammar.models import PairScoreDelta, ShotPairRule
from app.services.shot_grammar.rules import PAIR_RULES


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(x)))


def _event_type(analysis: Any) -> str:
    we = getattr(analysis, "wedding_event", None)
    if we is not None:
        et = str(getattr(we, "event_type", "") or "general").lower()
        if et and et != "general":
            return et
    labels = {str(x).lower() for x in (getattr(analysis, "labels", None) or [])}
    if "first_dance" in labels or "firstdance" in labels:
        return "first_dance"
    if "hug" in labels or "embrace" in labels:
        return "blessings"
    return "general"


def _transition_categories(candidate: Any) -> Set[str]:
    transition = getattr(candidate, "transition", None)
    name = str(getattr(transition, "name", "") or "").lower()
    category = str(getattr(transition, "category", "") or "").lower()
    cats: Set[str] = set()
    if category:
        cats.add(category)
    try:
        from app.services.decision_engine.shared.catalogs import TRANSITION_CATALOG

        for cat, items in TRANSITION_CATALOG.items():
            if any(str(n) == name for n, _ in items):
                cats.add(str(cat))
    except Exception:
        pass
    soft = {"crossfade", "dissolve", "fade_to_black", "soft_cut"}
    flash = {"flash_cut", "whip_pan"}
    if name in soft:
        cats.add("soft")
    if name in flash:
        cats.add("flash")
        cats.add("dynamic")
    return cats


def _matching_rules(
    prev_event: str,
    curr_event: str,
    rules: Sequence[ShotPairRule] = PAIR_RULES,
) -> List[ShotPairRule]:
    out: List[ShotPairRule] = []
    for rule in rules:
        if prev_event in rule.prev_events and curr_event in rule.curr_events:
            out.append(rule)
    return out


def pair_score_adjustment(
    candidate: Any,
    analysis: Any,
    *,
    previous_analysis: Optional[Any] = None,
    phase: str = "",
) -> PairScoreDelta:
    if previous_analysis is None:
        return PairScoreDelta()

    prev_event = _event_type(previous_analysis)
    curr_event = _event_type(analysis)
    if prev_event == "general" and curr_event == "general":
        return PairScoreDelta()

    rules = _matching_rules(prev_event, curr_event)
    if not rules:
        return PairScoreDelta()

    trans_cats = _transition_categories(candidate)
    motion = str(getattr(getattr(candidate, "motion", None), "motion", "") or "").lower()
    duration = float(getattr(candidate, "duration", 0.0) or 0.0)
    effects = [str(x).lower() for x in (getattr(candidate, "effect_stack", None) or [])]

    total = 0.0
    fired: List[str] = []
    details: List[str] = []

    for rule in rules:
        strength = float(rule.weight)
        delta = 0.0

        if trans_cats.intersection(rule.prefer_transition_categories):
            delta += 0.06 * strength
            details.append(f"{rule.rule_id}:transition_fit")
        if trans_cats.intersection(rule.avoid_transition_categories):
            delta -= 0.08 * strength
            details.append(f"{rule.rule_id}:transition_avoid")

        if motion in rule.prefer_motions:
            delta += 0.07 * strength
            details.append(f"{rule.rule_id}:motion_fit")
        if motion in rule.avoid_motions:
            delta -= 0.08 * strength
            details.append(f"{rule.rule_id}:motion_avoid")

        target = float(rule.prefer_duration_sec)
        tol = float(rule.duration_tolerance_sec)
        if duration > 0 and target > 0:
            dist = abs(duration - target)
            if dist <= tol:
                delta += 0.05 * strength * (1.0 - dist / max(tol, 1e-6))
                details.append(f"{rule.rule_id}:duration_fit")
            elif rule.prefer_pacing == "slow" and duration < target - tol:
                delta -= 0.05 * strength

        if any(fx in ("shake", "flash_white", "zoom_blur") for fx in effects):
            delta -= 0.06 * strength

        if abs(delta) >= 0.005:
            fired.append(rule.rule_id)
            total += delta

    total = max(-0.22, min(0.22, total))
    return PairScoreDelta(adjustment=total, fired_rules=fired, details=details)


class ShotGrammarEngine:
    """Applies shot-pair grammar as candidate score adjustments."""

    def adjust_score(
        self,
        candidate: Any,
        analysis: Any,
        *,
        previous_analysis: Optional[Any] = None,
        phase: str = "",
    ) -> PairScoreDelta:
        return pair_score_adjustment(
            candidate,
            analysis,
            previous_analysis=previous_analysis,
            phase=phase,
        )
