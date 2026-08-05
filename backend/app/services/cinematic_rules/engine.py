"""
Cinematic Rules Engine.

Detects key wedding moments on a clip and adjusts Candidate Scoring so
cinematic treatments rank higher. Never hardcodes or forces a transition —
only signed score deltas.
"""

from __future__ import annotations

from typing import Any, List, Optional, Sequence

from app.services.cinematic_rules.models import (
    CinematicMoment,
    MomentMatch,
    RuleScoreDelta,
)
from app.services.cinematic_rules.rules import CINEMATIC_RULES, get_rule

_TRANSITION_NAME_TO_CATEGORIES: dict[str, set[str]] | None = None


def _transition_name_categories() -> dict[str, set[str]]:
    """Lazy load shared catalog — avoids import cycles with CandidateScorer."""
    global _TRANSITION_NAME_TO_CATEGORIES
    if _TRANSITION_NAME_TO_CATEGORIES is not None:
        return _TRANSITION_NAME_TO_CATEGORIES
    mapping: dict[str, set[str]] = {}
    try:
        from app.services.decision_engine.shared.catalogs import TRANSITION_CATALOG

        for cat, items in TRANSITION_CATALOG.items():
            for name, _dur in items:
                mapping.setdefault(str(name), set()).add(str(cat))
    except Exception:
        # Minimal fallback categories if DE package is mid-import
        soft = {"crossfade", "dissolve", "soft_cut", "fade_to_black"}
        dynamic = {"hard_cut", "whip_pan", "flash_cut"}
        for name in soft:
            mapping.setdefault(name, set()).add("soft")
        for name in dynamic:
            mapping.setdefault(name, set()).add("dynamic")
        mapping.setdefault("flash_cut", set()).add("flash")
    _TRANSITION_NAME_TO_CATEGORIES = mapping
    return mapping


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(x)))


def _tokens(analysis: Any) -> set[str]:
    out: set[str] = set()
    for raw in list(getattr(analysis, "labels", None) or []):
        t = str(raw or "").lower().replace("-", "_").replace(" ", "_")
        if t:
            out.add(t)
            for part in t.split("_"):
                if part:
                    out.add(part)
    stype = str(getattr(getattr(analysis, "visual", None), "scene_type", "") or "").lower()
    if stype:
        out.add(stype)
    we = getattr(analysis, "wedding_event", None)
    if we is not None:
        et = str(getattr(we, "event_type", "") or "").lower()
        if et:
            out.add(et)
    return out


def detect_moments(
    analysis: Any,
    *,
    phase: str = "",
) -> List[MomentMatch]:
    """Return active cinematic moments for this clip (may be empty)."""
    matches: List[MomentMatch] = []
    tokens = _tokens(analysis)
    visual = getattr(analysis, "visual", None)
    emotions = getattr(analysis, "emotions", None)
    story = getattr(analysis, "story", None)
    persons = getattr(analysis, "persons", None)
    wedding = getattr(analysis, "wedding_event", None)

    eye = float(getattr(visual, "eye_contact", 0.0) or 0.0)
    faces = int(getattr(visual, "faces", 0) or 0)
    emotional = float(getattr(emotions, "emotional", 0.0) or 0.0)
    romantic = float(getattr(emotions, "romantic", 0.0) or getattr(story, "romantic", 0.0) or 0.0)
    calm = float(getattr(emotions, "calm", 0.0) or 0.0)
    celebration = float(getattr(emotions, "celebration", 0.0) or 0.0)
    story_emotional = float(getattr(story, "emotional", 0.0) or 0.0)
    couple = bool(getattr(persons, "couple_present", False))
    has_bride = bool(getattr(persons, "has_bride", False))
    wedding_type = str(getattr(wedding, "event_type", "") or "").lower()
    wedding_conf = float(getattr(wedding, "confidence", 0.0) or 0.0)
    wedding_emo = float(getattr(wedding, "emotional_weight", 0.0) or 0.0)
    phase_l = (phase or "").lower()

    # ── Emotional moments ───────────────────────────────────────
    emo_reasons: List[str] = []
    emo_strength = 0.0
    if wedding_type in ("vows", "vidaai", "blessings", "first_look", "pheras", "ceremony"):
        emo_strength = max(emo_strength, 0.55 + 0.35 * wedding_conf)
        emo_reasons.append(f"wedding_event:{wedding_type}")
    if emotional >= 0.55 or story_emotional >= 0.6:
        emo_strength = max(emo_strength, 0.45 + 0.45 * max(emotional, story_emotional))
        emo_reasons.append("emotion_confidence")
    if phase_l == "emotional":
        emo_strength = max(emo_strength, 0.5)
        emo_reasons.append("phase:emotional")
    if wedding_emo >= 0.75 and wedding_conf >= 0.45:
        emo_strength = max(emo_strength, 0.4 + 0.4 * wedding_emo)
        emo_reasons.append("wedding_emotional_weight")
    if emo_strength >= 0.4:
        matches.append(
            MomentMatch(
                moment=CinematicMoment.EMOTIONAL.value,
                strength=_clamp(emo_strength),
                reasons=emo_reasons,
            )
        )

    # ── Eye contact ─────────────────────────────────────────────
    eye_reasons: List[str] = []
    eye_strength = 0.0
    if eye >= 0.55 and faces >= 1:
        eye_strength = max(eye_strength, 0.4 + 0.55 * eye)
        eye_reasons.append(f"eye_contact:{eye:.2f}")
    if "eye" in tokens or "eyes" in tokens or "gaze" in tokens:
        eye_strength = max(eye_strength, 0.7)
        eye_reasons.append("label:eye")
    if faces >= 1 and romantic >= 0.55 and calm >= 0.4 and eye >= 0.4:
        eye_strength = max(eye_strength, 0.55)
        eye_reasons.append("romantic_gaze")
    if eye_strength >= 0.45:
        matches.append(
            MomentMatch(
                moment=CinematicMoment.EYE_CONTACT.value,
                strength=_clamp(eye_strength),
                reasons=eye_reasons,
            )
        )

    # ── Hugs ────────────────────────────────────────────────────
    hug_reasons: List[str] = []
    hug_strength = 0.0
    if any(t in tokens for t in ("hug", "hugs", "embrace", "embracing")):
        hug_strength = 0.9
        hug_reasons.append("label:hug")
    if couple and romantic >= 0.6 and emotional >= 0.45 and faces >= 2:
        hug_strength = max(hug_strength, 0.5 + 0.25 * romantic)
        hug_reasons.append("couple_close_emotion")
    if hug_strength >= 0.45:
        matches.append(
            MomentMatch(
                moment=CinematicMoment.HUGS.value,
                strength=_clamp(hug_strength),
                reasons=hug_reasons,
            )
        )

    # ── Ring exchange ───────────────────────────────────────────
    ring_reasons: List[str] = []
    ring_strength = 0.0
    if wedding_type == "ring_exchange":
        ring_strength = max(ring_strength, 0.7 + 0.25 * wedding_conf)
        ring_reasons.append("wedding_event:ring_exchange")
    if any(t in tokens for t in ("ring", "rings", "ring_exchange")):
        ring_strength = max(ring_strength, 0.85)
        ring_reasons.append("label:ring")
    if ring_strength >= 0.45:
        matches.append(
            MomentMatch(
                moment=CinematicMoment.RING_EXCHANGE.value,
                strength=_clamp(ring_strength),
                reasons=ring_reasons,
            )
        )

    # ── Bride entry ─────────────────────────────────────────────
    bride_reasons: List[str] = []
    bride_strength = 0.0
    if wedding_type == "bride_entry":
        bride_strength = max(bride_strength, 0.75 + 0.2 * wedding_conf)
        bride_reasons.append("wedding_event:bride_entry")
    if any(t in tokens for t in ("bride_entry", "bridal", "bride_entrance")):
        bride_strength = max(bride_strength, 0.8)
        bride_reasons.append("label:bride_entry")
    if has_bride and phase_l in ("opening", "intro") and not couple:
        bride_strength = max(bride_strength, 0.5)
        bride_reasons.append("bride_opening")
    if bride_strength >= 0.45:
        matches.append(
            MomentMatch(
                moment=CinematicMoment.BRIDE_ENTRY.value,
                strength=_clamp(bride_strength),
                reasons=bride_reasons,
            )
        )

    # ── First dance ─────────────────────────────────────────────
    dance_reasons: List[str] = []
    dance_strength = 0.0
    if any(t in tokens for t in ("first_dance", "firstdance")):
        dance_strength = 0.95
        dance_reasons.append("label:first_dance")
    if wedding_type == "dance" and couple:
        dance_strength = max(dance_strength, 0.65 + 0.2 * wedding_conf)
        dance_reasons.append("wedding_event:dance+couple")
    if phase_l == "dance" and couple and celebration < 0.85:
        # Couple on dance phase without pure party chaos → first-dance-like
        dance_strength = max(dance_strength, 0.55 + 0.2 * romantic)
        dance_reasons.append("phase:dance+couple")
    if dance_strength >= 0.45:
        matches.append(
            MomentMatch(
                moment=CinematicMoment.FIRST_DANCE.value,
                strength=_clamp(dance_strength),
                reasons=dance_reasons,
            )
        )

    matches.sort(key=lambda m: m.strength, reverse=True)
    return matches


def _transition_categories(candidate: Any) -> set[str]:
    transition = getattr(candidate, "transition", None)
    name = str(getattr(transition, "name", "") or "").lower()
    category = str(getattr(transition, "category", "") or "").lower()
    cats = set(_transition_name_categories().get(name, set()))
    if category:
        cats.add(category)
    return cats


def score_candidate_adjustment(
    candidate: Any,
    analysis: Any,
    *,
    phase: str = "",
    moments: Optional[Sequence[MomentMatch]] = None,
) -> RuleScoreDelta:
    """
    Compute a signed score delta for one candidate under active cinematic rules.

    Positive when the candidate's grammar fits the moment; negative when it
    fights it. Does not mutate the candidate or pick a transition.
    """
    active = list(moments) if moments is not None else detect_moments(analysis, phase=phase)
    if not active:
        return RuleScoreDelta()

    total = 0.0
    fired: List[str] = []
    details: List[str] = []

    trans_cats = _transition_categories(candidate)
    motion = str(getattr(getattr(candidate, "motion", None), "motion", "") or "").lower()
    effects = [str(x).lower() for x in (getattr(candidate, "effect_stack", None) or [])]
    duration = float(getattr(candidate, "duration", 0.0) or 0.0)
    speed = float(getattr(candidate, "speed", 1.0) or 1.0)

    for match in active:
        rule = get_rule(match.moment)
        if rule is None:
            continue
        strength = _clamp(match.strength) * float(rule.weight)
        delta = 0.0

        # Transition category fit (never force a name)
        prefer_hit = bool(trans_cats.intersection(rule.prefer_transition_categories))
        avoid_hit = bool(trans_cats.intersection(rule.avoid_transition_categories))
        if prefer_hit:
            delta += 0.07 * strength
            details.append(f"{rule.moment}:transition_category_fit")
        if avoid_hit:
            delta -= 0.09 * strength
            details.append(f"{rule.moment}:transition_category_avoid")
        # Soft names still help even if category metadata is missing
        soft_names = {"crossfade", "dissolve", "fade_to_black", "soft_cut"}
        hard_names = {"flash_cut", "whip_pan", "hard_cut"}
        tname = str(getattr(getattr(candidate, "transition", None), "name", "") or "").lower()
        if not prefer_hit and tname in soft_names and "soft" in rule.prefer_transition_categories:
            delta += 0.05 * strength
            details.append(f"{rule.moment}:soft_transition_fit")
        if tname in hard_names and "flash" in rule.avoid_transition_categories:
            delta -= 0.06 * strength
            details.append(f"{rule.moment}:hard_transition_penalty")

        # Motion fit
        if motion in rule.prefer_motions:
            delta += 0.08 * strength
            details.append(f"{rule.moment}:motion_fit")
        if motion in rule.avoid_motions:
            delta -= 0.09 * strength
            details.append(f"{rule.moment}:motion_avoid")

        # Duration / pacing
        target = float(rule.prefer_duration_sec)
        tol = float(rule.duration_tolerance_sec)
        if duration > 0 and target > 0:
            dist = abs(duration - target)
            if dist <= tol:
                delta += 0.05 * strength * (1.0 - dist / max(tol, 1e-6))
                details.append(f"{rule.moment}:duration_fit")
            elif duration + 0.15 < target - tol and rule.prefer_pacing == "slow":
                delta -= 0.06 * strength
                details.append(f"{rule.moment}:too_short")
            elif duration > target + tol and rule.prefer_pacing == "fast":
                delta -= 0.04 * strength
                details.append(f"{rule.moment}:too_long")

        # Speed
        if abs(speed - float(rule.prefer_speed)) <= 0.12:
            delta += 0.02 * strength
        elif rule.prefer_pacing == "slow" and speed > 1.08:
            delta -= 0.05 * strength
            details.append(f"{rule.moment}:speed_too_fast")

        # Effects to avoid
        if any(fx in rule.avoid_effects for fx in effects):
            delta -= 0.08 * strength
            details.append(f"{rule.moment}:aggressive_fx")
        elif not effects and rule.prefer_pacing in ("slow", "medium"):
            delta += 0.02 * strength

        if abs(delta) >= 0.005:
            fired.append(rule.moment)
            total += delta

    # Cap so cinematic rules refine ranking without dominating base scorer
    total = max(-0.28, min(0.28, total))
    return RuleScoreDelta(adjustment=total, fired_rules=fired, details=details)


class CinematicRulesEngine:
    """Applies cinematic moment rules as candidate score adjustments."""

    def detect(self, analysis: Any, *, phase: str = "") -> List[MomentMatch]:
        return detect_moments(analysis, phase=phase)

    def adjust_score(
        self,
        candidate: Any,
        analysis: Any,
        *,
        phase: str = "",
        moments: Optional[Sequence[MomentMatch]] = None,
    ) -> RuleScoreDelta:
        return score_candidate_adjustment(
            candidate, analysis, phase=phase, moments=moments
        )
