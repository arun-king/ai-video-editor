"""Build ClipAnalysis from existing Scene / Beat / music context (v1 heuristic)."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence

from app.services.decision_engine.models import (
    ClipAnalysis,
    ClipScores,
    EmotionFeatures,
    MusicFeatures,
    StoryFeatures,
    VisualFeatures,
)
from app.services.person_tracking.models import PersonContinuity
from app.services.timeline.models import Beat, Scene
from app.services.wedding_knowledge.classifier import annotation_from_scene


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(x)))


def _beat_at(beats: Sequence[Beat], t: float) -> Optional[Beat]:
    if not beats:
        return None
    best = beats[0]
    best_d = abs(best.timestamp - t)
    for b in beats[1:]:
        d = abs(b.timestamp - t)
        if d < best_d:
            best, best_d = b, d
    return best


def _structure_from_beats(beats: Sequence[Beat], music_duration: float = 0.0) -> List[Dict[str, Any]]:
    """Build timestamped section spans from Beat.section annotations."""
    try:
        from app.services.music_structure_service import structure_spans_from_beats

        spans = structure_spans_from_beats(beats)
        if spans and music_duration > 0:
            spans[-1]["end"] = round(float(music_duration), 3)
        return spans
    except Exception:
        return []


def _section_span_at(
    structure: Sequence[Dict[str, Any]],
    t: float,
) -> Optional[Dict[str, Any]]:
    if not structure:
        return None
    t = float(t)
    for i, sec in enumerate(structure):
        start = float(sec.get("start", 0.0) or 0.0)
        end = float(sec.get("end", 0.0) or 0.0)
        last = i == len(structure) - 1
        if last and t >= start - 1e-6:
            return sec
        if start - 1e-6 <= t < end - 1e-9:
            return sec
    return structure[-1]


def _music_section(
    beats: Sequence[Beat],
    t: float,
    music_duration: float,
    structure: Sequence[Dict[str, Any]] | None = None,
) -> str:
    span = _section_span_at(structure or [], t)
    if span and span.get("label"):
        return str(span["label"])
    b = _beat_at(beats, t)
    if b and getattr(b, "section", None):
        return str(b.section)
    if music_duration <= 0:
        return "verse"
    r = t / music_duration
    if r < 0.08:
        return "intro"
    if r < 0.28:
        return "verse"
    if r < 0.38:
        return "pre-chorus"
    if r < 0.55:
        return "chorus"
    if r < 0.68:
        return "bridge"
    if r < 0.82:
        return "drop"
    return "outro"


def scene_to_analysis(
    scene: Scene,
    *,
    beats: Sequence[Beat] | None = None,
    music_duration: float = 0.0,
    music_time: float = 0.0,
    bpm: float = 100.0,
    music_structure: Sequence[Dict[str, Any]] | None = None,
) -> ClipAnalysis:
    beats = beats or []
    labels = list(getattr(scene, "labels", None) or [])
    stype = (getattr(scene, "type", None) or "general").lower()
    motion = _clamp(getattr(scene, "motion", 0.0) or 0.0)
    highlight = _clamp(getattr(scene, "highlight", 0.0) or 0.0)
    emotion = _clamp(getattr(scene, "emotion", 0.0) or 0.0)
    visual_quality = _clamp(
        getattr(scene, "visual_quality", None) or highlight or 0.0
    )
    camera_movement = _clamp(getattr(scene, "camera_movement", 0.0) or 0.0)
    face_count_raw = float(getattr(scene, "face_count", 0.0) or 0.0)

    # Prefer real highlight face counts; fall back to label heuristics
    if face_count_raw > 0:
        faces = int(round(face_count_raw))
    else:
        faces = 1 if stype in ("faces", "smiles", "couple", "portrait") or "face" in labels else 0
        if "crowd" in labels or stype in ("crowd", "group"):
            faces = max(faces, 3)
        if "faces" in labels:
            faces = max(faces, 1)

    smile = emotion if stype == "smiles" or "smiles" in labels else emotion * 0.6
    vision = dict(getattr(scene, "vision_signals", None) or {})
    eye_from_vision = float(vision.get("eye_contact", 0.0) or 0.0)
    emotions = EmotionFeatures.from_mapping(getattr(scene, "emotions", None) or {})
    if emotions.confidence <= 0 and emotion > 0:
        # Legacy smile-only scenes: soft-fill happy/emotional from scalar emotion
        emotions = EmotionFeatures.from_mapping(
            {
                "happy": emotion,
                "romantic": emotion * 0.55,
                "emotional": emotion * 0.7,
                "calm": max(0.0, 0.55 - emotion * 0.4),
                "celebration": emotion * 0.35 if motion > 0.4 else 0.1,
                "excited": motion * 0.5,
            }
        )
    celebration = (
        0.8
        if stype in ("dancing", "celebration", "dance") or "dancing" in labels or "dance" in labels
        else max(0.2 * motion, emotions.celebration)
    )
    romantic = (
        0.75
        if stype in ("couple", "romantic") or "romantic" in labels
        else max(emotion * 0.5, emotions.romantic)
    )
    if emotions.romantic > romantic:
        romantic = emotions.romantic
    if emotions.celebration > celebration:
        celebration = emotions.celebration
    dramatic = highlight * 0.7 + motion * 0.3 + 0.15 * emotions.excited
    # Stable framing ≈ high visual quality and low camera shake
    stability = _clamp(0.55 * visual_quality + 0.45 * (1.0 - camera_movement), 0.15, 1.0)
    if camera_movement >= 0.45:
        cam_move = "dynamic"
    elif camera_movement >= 0.2:
        cam_move = "moving"
    elif faces > 0:
        cam_move = "hold"
    else:
        cam_move = "unknown"

    beat = _beat_at(beats, music_time)
    structure = list(music_structure) if music_structure else _structure_from_beats(beats, music_duration)
    span = _section_span_at(structure, music_time)
    section = _music_section(beats, music_time, music_duration, structure)
    strength = float(getattr(beat, "strength", 1.0) or 1.0) if beat else 1.0
    near_drop = section in ("chorus", "drop") and strength >= 1.25
    ending = section == "outro" or (music_duration > 0 and music_time / music_duration > 0.9)
    # Phrase boundaries: section changes + strong drops / bookends
    phrase_boundary = bool(
        near_drop
        or section in ("intro", "outro", "pre-chorus", "drop")
        or (span and abs(music_time - float(span.get("start", 0.0) or 0.0)) < 0.35)
    )

    visual = VisualFeatures(
        motion=motion,
        cam_move=cam_move,
        faces=faces,
        smile=_clamp(max(smile, emotions.happy)),
        eye_contact=_clamp(max(0.5 + emotion * 0.3, eye_from_vision) if faces else eye_from_vision * 0.5),
        crowd=_clamp(0.8 if faces >= 3 else (0.35 if faces >= 2 else 0.1)),
        indoor_outdoor="unknown",
        brightness=0.5,
        scene_type=stype,
        highlight=highlight,
        stability=stability,
    )
    music = MusicFeatures(
        beat_strength=strength,
        bpm=bpm,
        section=section,
        near_drop=near_drop or section == "drop",
        phrase_boundary=phrase_boundary,
        ending=ending,
        structure=list(structure),
        section_start=float(span.get("start", 0.0) or 0.0) if span else 0.0,
        section_end=float(span.get("end", 0.0) or 0.0) if span else 0.0,
    )
    person_roles = list(getattr(scene, "person_roles", None) or [])
    role_weights = {r: round(1.0 / max(1, len(person_roles)), 4) for r in person_roles}
    persons = PersonContinuity(
        person_ids=list(getattr(scene, "person_ids", None) or []),
        roles=person_roles,
        has_bride=bool(getattr(scene, "has_bride", False)),
        has_groom=bool(getattr(scene, "has_groom", False)),
        has_family=bool(getattr(scene, "has_family", False)),
        has_guests=bool(getattr(scene, "has_guests", False)),
        primary_role=(person_roles[0] if person_roles else None),
        continuity_score=_clamp(float(getattr(scene, "person_continuity", 0.0) or 0.0)),
        role_weights=role_weights,
        couple_present=bool(getattr(scene, "couple_present", False)),
    )
    if persons.has_bride and persons.has_groom:
        persons.couple_present = True
    couple_bonus = 0.2 if persons.couple_present else (0.1 if persons.has_bride or persons.has_groom else 0.0)
    family_bonus = 0.08 if persons.has_family else 0.0
    guest_bonus = 0.05 if persons.has_guests else 0.0

    wedding_event = annotation_from_scene(scene)
    # If Scene was not enriched yet, classify on the fly for Story Planning
    if float(getattr(scene, "wedding_event_confidence", 0.0) or 0.0) <= 0.0 and not getattr(
        scene, "wedding_event_data", None
    ):
        try:
            from app.services.wedding_knowledge.classifier import classify_scene

            wedding_event = classify_scene(scene)
        except Exception:
            pass
    we_conf = _clamp(wedding_event.confidence)
    we_imp = _clamp(wedding_event.importance)
    we_emo = _clamp(wedding_event.emotional_weight)

    story_emotional = _clamp(
        max(emotion, emotions.emotional, we_emo * we_conf) + 0.1 * persons.continuity_score
    )
    phase_affinity = {
        "opening": _clamp(
            highlight * 0.4
            + visual_quality * 0.2
            + (0.2 if faces else 0.0)
            + couple_bonus * 0.5
            + 0.15 * emotions.happy
            + wedding_event.phase_boost("opening")
        ),
        "intro": _clamp(
            visual_quality * 0.35
            + (0.25 if faces else 0.1)
            + family_bonus
            + 0.15 * emotions.calm
            + wedding_event.phase_boost("intro")
        ),
        "prep": _clamp(
            0.35
            + (0.2 if faces else 0.0)
            + family_bonus
            + 0.25 * emotions.calm
            + wedding_event.phase_boost("prep")
        ),
        "ceremony": _clamp(
            0.4
            + emotions.emotional * 0.35
            + emotions.romantic * 0.2
            + emotions.calm * 0.15
            + (0.15 if faces else 0.0)
            - motion * 0.1
            + couple_bonus
            + 0.12 * persons.continuity_score
            + wedding_event.phase_boost("ceremony")
        ),
        "emotional": _clamp(
            emotions.emotional * 0.55
            + emotions.romantic * 0.25
            + story_emotional * 0.2
            + couple_bonus
            + family_bonus
            + wedding_event.phase_boost("emotional")
        ),
        "dance": _clamp(
            emotions.celebration * 0.45
            + emotions.excited * 0.35
            + celebration * 0.3
            + motion * 0.35
            + guest_bonus
            + wedding_event.phase_boost("dance")
        ),
        "celebration": _clamp(
            emotions.celebration * 0.5
            + emotions.happy * 0.25
            + emotions.excited * 0.15
            + smile * 0.15
            + guest_bonus
            + family_bonus
            + wedding_event.phase_boost("celebration")
        ),
        "highlights": _clamp(
            0.5 * highlight
            + 0.2 * visual_quality
            + 0.15 * dramatic
            + 0.1 * persons.continuity_score
            + 0.1 * emotions.happy
            + wedding_event.phase_boost("highlights")
            + 0.15 * we_imp * we_conf
        ),
        "ending": _clamp(
            (0.5 if ending else emotion * 0.3 + visual_quality * 0.15)
            + couple_bonus
            + 0.15 * emotions.emotional
            + 0.15 * emotions.romantic
            + 0.1 * persons.continuity_score
            + wedding_event.phase_boost("ending")
        ),
    }
    story = StoryFeatures(
        emotional=story_emotional,
        energy=_clamp(
            0.35 * motion
            + 0.3 * highlight
            + 0.2 * celebration
            + 0.15 * emotions.excited
            + (0.12 if wedding_event.recommended_pacing == "fast" else 0.0)
        ),
        romantic=_clamp(romantic + couple_bonus * 0.5 + 0.1 * we_emo * we_conf),
        celebration=_clamp(celebration + guest_bonus),
        dramatic=_clamp(dramatic + 0.1 * we_imp * we_conf),
        phase_affinity=phase_affinity,
    )
    # Scalar emotion score blends multi-class confidences for legacy consumers
    emotion_score = _clamp(
        0.28 * emotions.happy
        + 0.22 * emotions.emotional
        + 0.18 * emotions.romantic
        + 0.12 * emotions.celebration
        + 0.10 * emotions.excited
        + 0.10 * max(emotion, emotions.calm * 0.5)
    )
    story_importance = _clamp(
        0.25 * highlight
        + 0.15 * emotion_score
        + 0.12 * romantic
        + 0.10 * _clamp(faces / 2.0)
        + 0.12 * persons.continuity_score
        + 0.08 * emotions.emotional
        + 0.18 * we_imp * max(0.35, we_conf)
    )
    scores = ClipScores(
        emotion=_clamp(emotion_score),
        beauty=_clamp(0.45 * visual_quality + 0.3 * emotion_score + (0.2 if faces else 0) + 0.05),
        motion=_clamp(motion),
        highlight=_clamp(highlight),
        smile=_clamp(max(smile, emotions.happy)),
        story_importance=story_importance,
        energy=_clamp(story.energy),
        camera_quality=stability,
    )

    enriched = (
        bool(labels)
        or face_count_raw > 0
        or visual_quality > 0
        or emotions.confidence > 0
        or wedding_event.event_type not in ("", "general")
    )
    confidence = 0.76 if enriched else 0.55
    if we_conf >= 0.55 and wedding_event.event_type != "general":
        confidence = max(confidence, 0.8)

    return ClipAnalysis(
        clip_id=str(scene.id),
        video_id=str(getattr(scene, "video_id", None) or scene.id),
        source_start=float(scene.start),
        source_end=float(scene.end),
        visual=visual,
        music=music,
        story=story,
        scores=scores,
        confidence=confidence,
        labels=labels,
        persons=persons,
        emotions=emotions,
        wedding_event=wedding_event,
    )


def analyses_from_scenes(
    scenes: Sequence[Scene],
    *,
    beats: Sequence[Beat] | None = None,
    music_duration: float = 0.0,
    bpm: float = 100.0,
    music_times: Optional[Sequence[float]] = None,
    music_structure: Sequence[Dict[str, Any]] | None = None,
) -> List[ClipAnalysis]:
    structure = list(music_structure) if music_structure else _structure_from_beats(beats or [], music_duration)
    out: List[ClipAnalysis] = []
    for i, scene in enumerate(scenes):
        mt = float(music_times[i]) if music_times and i < len(music_times) else 0.0
        out.append(
            scene_to_analysis(
                scene,
                beats=beats,
                music_duration=music_duration,
                music_time=mt,
                bpm=bpm,
                music_structure=structure,
            )
        )
    return out
