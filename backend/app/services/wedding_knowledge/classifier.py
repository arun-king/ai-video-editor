"""Classify Scenes into wedding events using knowledge + scene cues."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.services.timeline.models import Scene
from app.services.wedding_knowledge.catalog import (
    WEDDING_EVENT_KNOWLEDGE,
    get_event_knowledge,
    knowledge_for_step,
)
from app.services.wedding_knowledge.models import (
    WeddingEventAnnotation,
    WeddingEventType,
)
from app.services.wedding_knowledge.vision import score_events_from_vision

logger = logging.getLogger(__name__)

# Keyword / label / type cues → event type scores
_CUE_MAP: Dict[str, Tuple[str, float]] = {
    # entries
    "baraat": (WeddingEventType.BARAAT.value, 1.0),
    "procession": (WeddingEventType.BARAAT.value, 0.7),
    "groom_entry": (WeddingEventType.GROOM_ENTRY.value, 1.0),
    "groom": (WeddingEventType.GROOM_ENTRY.value, 0.35),
    "bride_entry": (WeddingEventType.BRIDE_ENTRY.value, 1.0),
    "bridal": (WeddingEventType.BRIDE_ENTRY.value, 0.55),
    "bride": (WeddingEventType.BRIDE_ENTRY.value, 0.3),
    # prep rituals
    "haldi": (WeddingEventType.HALDI.value, 1.0),
    "mehendi": (WeddingEventType.MEHENDI.value, 1.0),
    "mehndi": (WeddingEventType.MEHENDI.value, 1.0),
    "prep": (WeddingEventType.PREP.value, 0.7),
    "getting_ready": (WeddingEventType.PREP.value, 0.85),
    "ready": (WeddingEventType.PREP.value, 0.4),
    # ceremony
    "ceremony": (WeddingEventType.CEREMONY.value, 0.9),
    "mandap": (WeddingEventType.CEREMONY.value, 0.95),
    "ritual": (WeddingEventType.CEREMONY.value, 0.7),
    "marriage": (WeddingEventType.CEREMONY.value, 0.85),
    "vows": (WeddingEventType.VOWS.value, 1.0),
    "phera": (WeddingEventType.PHERAS.value, 1.0),
    "pheras": (WeddingEventType.PHERAS.value, 1.0),
    "rounding": (WeddingEventType.PHERAS.value, 0.9),
    "ring": (WeddingEventType.RING_EXCHANGE.value, 0.85),
    "rings": (WeddingEventType.RING_EXCHANGE.value, 0.85),
    # couple
    "first_look": (WeddingEventType.FIRST_LOOK.value, 1.0),
    "couple": (WeddingEventType.COUPLE_PORTRAIT.value, 0.55),
    "romantic": (WeddingEventType.FIRST_LOOK.value, 0.45),
    "portrait": (WeddingEventType.COUPLE_PORTRAIT.value, 0.5),
    # guests / gifts
    "blessing": (WeddingEventType.BLESSINGS.value, 0.9),
    "blessings": (WeddingEventType.BLESSINGS.value, 0.9),
    "guest": (WeddingEventType.GUEST_REACTIONS.value, 0.55),
    "guests": (WeddingEventType.GUEST_REACTIONS.value, 0.55),
    "crowd": (WeddingEventType.GUEST_REACTIONS.value, 0.45),
    "audience": (WeddingEventType.GUEST_REACTIONS.value, 0.55),
    "gift": (WeddingEventType.GIFTS.value, 0.9),
    "gifts": (WeddingEventType.GIFTS.value, 0.9),
    "cake": (WeddingEventType.CAKE_CUTTING.value, 1.0),
    # dance / reception
    "sangeet": (WeddingEventType.SANGEET.value, 1.0),
    "dance": (WeddingEventType.DANCE.value, 0.85),
    "dancing": (WeddingEventType.DANCE.value, 0.9),
    "reception": (WeddingEventType.RECEPTION.value, 0.9),
    "stage": (WeddingEventType.RECEPTION.value, 0.55),
    # ending
    "vidaai": (WeddingEventType.VIDAAI.value, 1.0),
    "vidai": (WeddingEventType.VIDAAI.value, 1.0),
    "farewell": (WeddingEventType.VIDAAI.value, 0.8),
    "exit": (WeddingEventType.EXIT.value, 0.7),
    "sendoff": (WeddingEventType.EXIT.value, 0.85),
    "send_off": (WeddingEventType.EXIT.value, 0.85),
}


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(x)))


def _tokens_from_scene(scene: Scene) -> List[str]:
    tokens: List[str] = []
    stype = str(getattr(scene, "type", "") or "").lower().replace("-", "_").replace(" ", "_")
    if stype:
        tokens.append(stype)
    for raw in list(getattr(scene, "labels", None) or []):
        t = str(raw or "").lower().replace("-", "_").replace(" ", "_")
        if t:
            tokens.append(t)
            # also split compounds
            for part in t.replace("/", "_").split("_"):
                if part and part not in tokens:
                    tokens.append(part)
    return tokens


def _score_events_for_scene(
    scene: Scene,
    *,
    step_hint: Optional[str] = None,
) -> Tuple[Dict[str, float], Dict[str, List[str]]]:
    scores: Dict[str, float] = {k: 0.0 for k in WEDDING_EVENT_KNOWLEDGE}
    reasons_boost: Dict[str, List[str]] = {k: [] for k in WEDDING_EVENT_KNOWLEDGE}

    for token in _tokens_from_scene(scene):
        cue = _CUE_MAP.get(token)
        if not cue:
            continue
        event_type, weight = cue
        scores[event_type] = scores.get(event_type, 0.0) + weight
        reasons_boost[event_type].append(f"cue:{token}")

    # Person-role priors
    has_bride = bool(getattr(scene, "has_bride", False))
    has_groom = bool(getattr(scene, "has_groom", False))
    has_family = bool(getattr(scene, "has_family", False))
    has_guests = bool(getattr(scene, "has_guests", False))
    couple = bool(getattr(scene, "couple_present", False)) or (has_bride and has_groom)
    roles = [str(r).lower() for r in (getattr(scene, "person_roles", None) or [])]

    if couple:
        scores[WeddingEventType.COUPLE_PORTRAIT.value] += 0.35
        scores[WeddingEventType.CEREMONY.value] += 0.25
        scores[WeddingEventType.FIRST_LOOK.value] += 0.2
        reasons_boost[WeddingEventType.COUPLE_PORTRAIT.value].append("couple_present")
    elif has_bride and "bride" in roles:
        scores[WeddingEventType.BRIDE_ENTRY.value] += 0.35
        scores[WeddingEventType.PREP.value] += 0.15
    elif has_groom and "groom" in roles:
        scores[WeddingEventType.GROOM_ENTRY.value] += 0.3
    if has_family and not couple:
        scores[WeddingEventType.FAMILY_WELCOME.value] += 0.25
        scores[WeddingEventType.BLESSINGS.value] += 0.15
    if has_guests and not couple:
        scores[WeddingEventType.GUEST_REACTIONS.value] += 0.3
        scores[WeddingEventType.RECEPTION.value] += 0.15

    # Emotion / motion priors
    emotions = dict(getattr(scene, "emotions", None) or {})
    motion = float(getattr(scene, "motion", 0.0) or 0.0)
    emotion = float(getattr(scene, "emotion", 0.0) or 0.0)
    romantic = float(emotions.get("romantic", 0.0) or 0.0)
    emotional = float(emotions.get("emotional", 0.0) or 0.0)
    celebration = float(emotions.get("celebration", 0.0) or 0.0)
    excited = float(emotions.get("excited", 0.0) or 0.0)
    calm = float(emotions.get("calm", 0.0) or 0.0)

    if romantic >= 0.55 or emotional >= 0.6:
        scores[WeddingEventType.VOWS.value] += 0.35 * max(romantic, emotional)
        scores[WeddingEventType.FIRST_LOOK.value] += 0.25 * romantic
        scores[WeddingEventType.VIDAAI.value] += 0.2 * emotional
    if celebration >= 0.55 or excited >= 0.55 or motion >= 0.65:
        scores[WeddingEventType.DANCE.value] += 0.4 * max(celebration, excited, motion)
        scores[WeddingEventType.SANGEET.value] += 0.25 * max(celebration, excited)
        scores[WeddingEventType.BARAAT.value] += 0.2 * motion
    if calm >= 0.55 and motion < 0.35:
        scores[WeddingEventType.CEREMONY.value] += 0.25
        scores[WeddingEventType.PREP.value] += 0.15

    # Wizard step prior (strong but not absolute)
    if step_hint and step_hint in WEDDING_EVENT_KNOWLEDGE:
        scores[step_hint] += 1.15
        reasons_boost[step_hint].append("step_hint")

    # Attach reasons onto scores via side channel
    return scores, reasons_boost


def classify_scene(
    scene: Scene,
    *,
    event_type: Optional[str] = None,
    step_id: Optional[str] = None,
) -> WeddingEventAnnotation:
    """
    Recognize the wedding event for one Scene.

    Uses knowledge catalog + highlight/person/emotion cues + optional wizard step.
    """
    step_knowledge = knowledge_for_step(step_id)
    step_hint = step_knowledge.event_type if step_knowledge else None

    # Non-wedding event types (birthday etc.) still get a soft general annotation
    if event_type and str(event_type).strip().lower() not in ("", "wedding"):
        knowledge = get_event_knowledge(WeddingEventType.GENERAL.value)
        return WeddingEventAnnotation.from_knowledge(
            knowledge,
            confidence=0.25,
            reasons=[f"event_type:{event_type}", "non_wedding_context"],
        )

    scores, reason_map = _score_events_for_scene(scene, step_hint=step_hint)
    vision_scores, vision_reasons = score_events_from_vision(scene)
    for etype, vscore in vision_scores.items():
        if vscore <= 0:
            continue
        scores[etype] = scores.get(etype, 0.0) + 1.15 * vscore
        reason_map.setdefault(etype, []).extend(vision_reasons.get(etype, []))
        reason_map[etype].append(f"vision_score:{vscore:.2f}")
    # Drop pure-zero general unless everything is empty
    ranked = sorted(
        ((etype, sc) for etype, sc in scores.items() if etype != WeddingEventType.GENERAL.value),
        key=lambda row: row[1],
        reverse=True,
    )
    if not ranked or ranked[0][1] <= 0.15:
        knowledge = get_event_knowledge(WeddingEventType.GENERAL.value)
        return WeddingEventAnnotation.from_knowledge(
            knowledge,
            confidence=0.3,
            reasons=["fallback:general"],
        )

    best_type, best_score = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else 0.0
    margin = best_score - second
    confidence = _clamp(0.35 + 0.25 * min(best_score, 2.5) / 2.5 + 0.25 * min(margin, 1.2) / 1.2)
    knowledge = get_event_knowledge(best_type)
    reasons = list(reason_map.get(best_type) or [])
    reasons.append(f"score:{best_score:.2f}")
    return WeddingEventAnnotation.from_knowledge(
        knowledge,
        confidence=confidence,
        reasons=reasons,
    )


def apply_wedding_events_to_scenes(
    scenes: Sequence[Scene],
    *,
    event_type: Optional[str] = None,
    step_id: Optional[str] = None,
) -> List[WeddingEventAnnotation]:
    """Mutate Scenes in place with wedding-event fields; return annotations."""
    out: List[WeddingEventAnnotation] = []
    for scene in scenes:
        ann = classify_scene(scene, event_type=event_type, step_id=step_id)
        _write_annotation_to_scene(scene, ann)
        out.append(ann)
    return out


def apply_wedding_events_to_scenes_safe(
    scenes: Sequence[Scene],
    *,
    event_type: Optional[str] = None,
    step_id: Optional[str] = None,
) -> List[WeddingEventAnnotation]:
    """Never raise — on failure leave scenes unchanged and return empty."""
    try:
        return apply_wedding_events_to_scenes(
            scenes, event_type=event_type, step_id=step_id
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Wedding Knowledge Engine failed (%s) — continuing without events", exc)
        return []


def _write_annotation_to_scene(scene: Scene, ann: WeddingEventAnnotation) -> None:
    scene.wedding_event = ann.event_type  # type: ignore[attr-defined]
    scene.wedding_event_label = ann.label  # type: ignore[attr-defined]
    scene.wedding_importance = float(ann.importance)  # type: ignore[attr-defined]
    scene.wedding_emotional_weight = float(ann.emotional_weight)  # type: ignore[attr-defined]
    scene.wedding_pacing = ann.recommended_pacing  # type: ignore[attr-defined]
    scene.wedding_transition_categories = list(ann.preferred_transition_categories)  # type: ignore[attr-defined]
    scene.wedding_camera_motion = list(ann.preferred_camera_motion)  # type: ignore[attr-defined]
    scene.wedding_clip_duration = float(ann.recommended_clip_duration)  # type: ignore[attr-defined]
    scene.wedding_story_phase = ann.story_phase  # type: ignore[attr-defined]
    scene.wedding_secondary_phases = list(ann.secondary_phases)  # type: ignore[attr-defined]
    scene.wedding_event_confidence = float(ann.confidence)  # type: ignore[attr-defined]
    scene.wedding_event_reasons = list(ann.reasons)  # type: ignore[attr-defined]
    scene.wedding_event_data = ann.to_dict()  # type: ignore[attr-defined]


def annotation_from_scene(scene: Any) -> WeddingEventAnnotation:
    data = getattr(scene, "wedding_event_data", None)
    if isinstance(data, dict) and data.get("event_type"):
        return WeddingEventAnnotation.from_mapping(data)
    if getattr(scene, "wedding_event", None):
        return WeddingEventAnnotation(
            event_type=str(scene.wedding_event),
            label=str(getattr(scene, "wedding_event_label", "") or scene.wedding_event),
            importance=float(getattr(scene, "wedding_importance", 0.35) or 0.35),
            emotional_weight=float(getattr(scene, "wedding_emotional_weight", 0.35) or 0.35),
            recommended_pacing=str(getattr(scene, "wedding_pacing", "medium") or "medium"),
            preferred_transition_categories=list(
                getattr(scene, "wedding_transition_categories", None) or ["cinematic", "soft"]
            ),
            preferred_camera_motion=list(
                getattr(scene, "wedding_camera_motion", None) or ["hold", "slow_zoom"]
            ),
            recommended_clip_duration=float(getattr(scene, "wedding_clip_duration", 2.8) or 2.8),
            story_phase=str(getattr(scene, "wedding_story_phase", "ceremony") or "ceremony"),
            secondary_phases=list(getattr(scene, "wedding_secondary_phases", None) or []),
            confidence=float(getattr(scene, "wedding_event_confidence", 0.4) or 0.4),
            reasons=list(getattr(scene, "wedding_event_reasons", None) or []),
        )
    return WeddingEventAnnotation()
