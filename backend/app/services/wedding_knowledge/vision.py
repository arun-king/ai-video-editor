"""Vision-backed wedding event scoring from MediaPipe-derived scene signals."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from app.services.wedding_knowledge.models import WeddingEventType


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(x)))


def _vision_from_scene(scene: Any) -> Dict[str, float]:
    raw = getattr(scene, "vision_signals", None) or {}
    if isinstance(raw, dict):
        return {str(k): float(v or 0.0) for k, v in raw.items()}
    return {}


def score_events_from_vision(scene: Any) -> Tuple[Dict[str, float], Dict[str, List[str]]]:
    """
    Score wedding event types from vision signals on a Scene.

    Complements cue/label classification — does not replace it.
    """
    v = _vision_from_scene(scene)
    if not v:
        return {}, {}

    scores: Dict[str, float] = {e.value: 0.0 for e in WeddingEventType}
    reasons: Dict[str, List[str]] = {e.value: [] for e in WeddingEventType}

    eye = v.get("eye_contact", 0.0)
    hand = v.get("hand_focus", 0.0)
    detail = v.get("detail_closeup", 0.0)
    crowd = v.get("wide_crowd", 0.0)
    couple = v.get("couple_frame", 0.0)
    walk = v.get("walking_entry", 0.0)
    embrace = v.get("embrace", 0.0)
    procession = v.get("procession", 0.0)
    closeup = v.get("closeup_face", 0.0)

    if eye >= 0.5:
        scores[WeddingEventType.VOWS.value] += 0.35 * eye
        scores[WeddingEventType.FIRST_LOOK.value] += 0.3 * eye
        reasons[WeddingEventType.VOWS.value].append(f"vision:eye_contact={eye:.2f}")

    if detail >= 0.45 or hand >= 0.45:
        ring_strength = max(detail, hand) * (0.75 + 0.25 * min(couple, 1.0))
        scores[WeddingEventType.RING_EXCHANGE.value] += 1.15 * ring_strength
        reasons[WeddingEventType.RING_EXCHANGE.value].append(
            f"vision:detail_closeup={detail:.2f},hand={hand:.2f}"
        )

    if walk >= 0.45 and closeup >= 0.35:
        scores[WeddingEventType.BRIDE_ENTRY.value] += 0.75 * walk
        reasons[WeddingEventType.BRIDE_ENTRY.value].append(f"vision:walking_entry={walk:.2f}")
    elif walk >= 0.4:
        scores[WeddingEventType.GROOM_ENTRY.value] += 0.55 * walk
        reasons[WeddingEventType.GROOM_ENTRY.value].append(f"vision:walking_entry={walk:.2f}")

    if embrace >= 0.45:
        scores[WeddingEventType.BLESSINGS.value] += 0.45 * embrace
        scores[WeddingEventType.VIDAAI.value] += 0.35 * embrace
        reasons[WeddingEventType.BLESSINGS.value].append(f"vision:embrace={embrace:.2f}")

    detail_shot = detail >= 0.4 or hand >= 0.4
    if couple >= 0.5 and eye >= 0.4 and not detail_shot:
        scores[WeddingEventType.FIRST_LOOK.value] += 0.55 * couple
        reasons[WeddingEventType.FIRST_LOOK.value].append(f"vision:couple_frame={couple:.2f}")

    if couple >= 0.45 and procession < 0.55:
        scores[WeddingEventType.DANCE.value] += 0.4 * couple
        reasons[WeddingEventType.DANCE.value].append("vision:couple_not_party")

    if procession >= 0.5:
        scores[WeddingEventType.BARAAT.value] += 0.7 * procession
        scores[WeddingEventType.DANCE.value] += 0.35 * procession
        reasons[WeddingEventType.BARAAT.value].append(f"vision:procession={procession:.2f}")

    if crowd >= 0.45:
        scores[WeddingEventType.GUEST_REACTIONS.value] += 0.55 * crowd
        scores[WeddingEventType.RECEPTION.value] += 0.25 * crowd
        reasons[WeddingEventType.GUEST_REACTIONS.value].append(f"vision:wide_crowd={crowd:.2f}")

    if couple >= 0.4 and eye >= 0.35 and procession < 0.45:
        scores[WeddingEventType.CEREMONY.value] += 0.35 * couple
        scores[WeddingEventType.PHERAS.value] += 0.25 * couple
        reasons[WeddingEventType.CEREMONY.value].append("vision:ceremony_couple")

    emotional = float((getattr(scene, "emotions", None) or {}).get("emotional", 0.0) or 0.0)
    if emotional >= 0.55 and eye >= 0.4:
        scores[WeddingEventType.VOWS.value] += 0.4 * emotional
        reasons[WeddingEventType.VOWS.value].append(f"vision:emotional={emotional:.2f}")

    return scores, reasons
