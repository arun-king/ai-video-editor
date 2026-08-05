"""Story planner — phase arc from style profile + music length + highlight/person/wedding-aware analyses."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Dict, List, Sequence

from app.services.decision_engine.models import ClipAnalysis, StoryPhasePlan, StoryPlan
from app.services.decision_engine.profiles import StyleProfile
from app.services.decision_engine.chronology import (
    blend_arc_shares,
    chronology_confidence,
    chronology_mode,
    footage_phase_shares,
    order_phases_chronologically,
)


PHASE_LABELS = {
    "opening": "Opening",
    "intro": "Introduction",
    "prep": "Preparation",
    "ceremony": "Ceremony",
    "celebration": "Celebration",
    "emotional": "Emotional",
    "dance": "Dance",
    "highlights": "Highlights",
    "ending": "Ending",
}


def build_story_plan(
    profile: StyleProfile,
    music_duration: float,
    analyses: Sequence[ClipAnalysis] | None = None,
) -> StoryPlan:
    """
    Build phase targets from the style arc, reweighted by analyses, then aligned
    to **footage chronological order** when wedding events are detected with
    sufficient confidence.
    """
    duration = max(8.0, float(music_duration or 60.0))
    shares = dict(profile.arc_shares) or {"intro": 0.2, "ceremony": 0.4, "ending": 0.4}
    if analyses:
        shares = _reweight_shares_from_analyses(shares, analyses)

    chrono_conf = chronology_confidence(analyses or [])
    footage_shares, footage_order = footage_phase_shares(analyses or [])
    mode = chronology_mode(chrono_conf)
    if footage_shares and chrono_conf >= 0.2:
        shares = blend_arc_shares(shares, footage_shares, confidence=chrono_conf)

    phase_order = order_phases_chronologically(shares, footage_order)
    if not phase_order:
        phase_order = list(shares.keys())

    total = sum(shares.get(p, 0.0) for p in phase_order) or sum(shares.values()) or 1.0
    phase_event_meta = _phase_event_metadata(analyses or [])
    phases: List[StoryPhasePlan] = []
    for pid in phase_order:
        share = float(shares.get(pid, 0.0) or 0.0)
        if share <= 0 and pid not in footage_order:
            continue
        meta = phase_event_meta.get(pid) or {}
        phases.append(
            StoryPhasePlan(
                id=pid,
                label=PHASE_LABELS.get(pid, pid.title()),
                target_sec=duration * (share / total),
                music_sections=_music_for_phase(pid),
                event_types=list(meta.get("event_types") or []),
                recommended_pacing=str(meta.get("recommended_pacing") or ""),
                preferred_transition_categories=list(
                    meta.get("preferred_transition_categories") or []
                ),
                preferred_camera_motion=list(meta.get("preferred_camera_motion") or []),
                recommended_clip_duration=float(meta.get("recommended_clip_duration") or 0.0),
            )
        )

    if not phases:
        # Fallback — preserve legacy behavior
        total = sum(shares.values()) or 1.0
        for pid, share in shares.items():
            meta = phase_event_meta.get(pid) or {}
            phases.append(
                StoryPhasePlan(
                    id=pid,
                    label=PHASE_LABELS.get(pid, pid.title()),
                    target_sec=duration * (share / total),
                    music_sections=_music_for_phase(pid),
                    event_types=list(meta.get("event_types") or []),
                    recommended_pacing=str(meta.get("recommended_pacing") or ""),
                    preferred_transition_categories=list(
                        meta.get("preferred_transition_categories") or []
                    ),
                    preferred_camera_motion=list(meta.get("preferred_camera_motion") or []),
                    recommended_clip_duration=float(
                        meta.get("recommended_clip_duration") or 0.0
                    ),
                )
            )

    return StoryPlan(
        style_id=profile.id,
        phases=phases,
        chronology_mode=mode,
        chronology_confidence=round(chrono_conf, 4),
        footage_phase_order=list(footage_order),
    )


def assign_phase_for_time(story: StoryPlan, t: float, total: float) -> str:
    if not story.phases or total <= 0:
        return "ceremony"
    # Cumulative by target_sec
    acc = 0.0
    for phase in story.phases:
        acc += phase.target_sec
        if t <= acc + 1e-6:
            return phase.id
    return story.phases[-1].id


def score_clip_for_phase(analysis: ClipAnalysis, phase_id: str) -> float:
    """
    Score how well a highlight-enriched clip fits a story phase.

    Considers: highlight, motion, faces, scene importance, visual quality,
    music, Person Tracking continuity, Emotion Detection, and Wedding Knowledge events.
    """
    aff = analysis.story.phase_affinity.get(phase_id, 0.3)
    face_sig = _clamp(analysis.visual.faces / 2.0)
    visual_quality = _clamp(
        0.6 * analysis.scores.highlight + 0.4 * analysis.scores.camera_quality
    )
    music_sections = _music_for_phase(phase_id)
    if analysis.music.section in music_sections:
        music_fit = _clamp(0.7 + 0.3 * min(1.5, analysis.music.beat_strength) / 1.5)
    else:
        music_fit = 0.35

    persons = getattr(analysis, "persons", None)
    continuity = _clamp(float(getattr(persons, "continuity_score", 0.0) or 0.0))
    has_bride = bool(getattr(persons, "has_bride", False))
    has_groom = bool(getattr(persons, "has_groom", False))
    has_family = bool(getattr(persons, "has_family", False))
    has_guests = bool(getattr(persons, "has_guests", False))
    couple = bool(getattr(persons, "couple_present", False)) or (has_bride and has_groom)

    emo = getattr(analysis, "emotions", None)
    happy = _clamp(float(getattr(emo, "happy", 0.0) or 0.0))
    romantic = _clamp(float(getattr(emo, "romantic", 0.0) or analysis.story.romantic or 0.0))
    emotional = _clamp(float(getattr(emo, "emotional", 0.0) or analysis.scores.emotion or 0.0))
    calm = _clamp(float(getattr(emo, "calm", 0.0) or 0.0))
    celebration_e = _clamp(
        float(getattr(emo, "celebration", 0.0) or analysis.story.celebration or 0.0)
    )
    excited = _clamp(float(getattr(emo, "excited", 0.0) or 0.0))

    wedding = getattr(analysis, "wedding_event", None)
    wedding_fit = 0.0
    wedding_importance = 0.0
    if wedding is not None:
        boost_fn = getattr(wedding, "phase_boost", None)
        if callable(boost_fn):
            wedding_fit = _clamp(float(boost_fn(phase_id)))
        wedding_importance = _clamp(
            float(getattr(wedding, "importance", 0.0) or 0.0)
            * float(getattr(wedding, "confidence", 0.0) or 0.0)
        )
        # Footage event phase matches output story phase
        event_phase = str(getattr(wedding, "story_phase", "") or "").lower()
        if event_phase and event_phase == phase_id:
            wedding_fit = max(wedding_fit, 0.45 * wedding_importance + 0.25)

    phase_boost = 0.0
    if phase_id in ("dance", "celebration"):
        phase_boost = (
            0.12 * analysis.scores.motion
            + 0.18 * celebration_e
            + 0.14 * excited
            + 0.08 * happy
            + 0.06 * (1.0 if has_guests else 0.0)
            + 0.04 * (1.0 if has_family else 0.0)
        )
    elif phase_id in ("emotional", "ceremony"):
        phase_boost = (
            0.18 * emotional
            + 0.12 * romantic
            + 0.10 * calm
            + 0.08 * face_sig
            + 0.12 * continuity
            + 0.08 * (1.0 if couple else 0.0)
            + 0.05 * (1.0 if has_bride or has_groom else 0.0)
        )
    elif phase_id in ("highlights", "opening", "intro"):
        phase_boost = (
            0.12 * analysis.scores.highlight
            + 0.08 * visual_quality
            + 0.10 * happy
            + 0.08 * continuity
            + 0.06 * calm
            + 0.04 * (1.0 if has_bride or has_groom else 0.0)
        )
    elif phase_id == "ending":
        phase_boost = (
            0.12 * emotional
            + 0.10 * romantic
            + 0.08 * (1.0 if analysis.music.ending else 0.0)
            + 0.10 * continuity
            + 0.08 * (1.0 if couple or has_bride or has_groom else 0.0)
        )
    elif phase_id == "prep":
        phase_boost = (
            0.14 * calm
            + 0.08 * (1.0 if has_family else 0.0)
            + 0.06 * face_sig
            + 0.05 * happy
        )

    base = (
        0.15 * analysis.scores.highlight
        + 0.12 * analysis.scores.motion
        + 0.08 * face_sig
        + 0.10 * analysis.scores.story_importance
        + 0.07 * visual_quality
        + 0.07 * analysis.scores.emotion
        + 0.07 * music_fit
        + 0.08 * continuity
        + 0.05 * max(happy, emotional, romantic, celebration_e, excited, calm)
        + 0.12 * wedding_fit
        + 0.05 * wedding_importance
        + phase_boost
    )
    return _clamp(0.40 * aff + 0.60 * _clamp(base))


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(x)))


def _mean(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    return float(sum(values) / len(values))


def _reweight_shares_from_analyses(
    shares: Dict[str, float],
    analyses: Sequence[ClipAnalysis],
) -> Dict[str, float]:
    """
    Adjust arc shares so phases with matching highlight / person / wedding-event
    content get more time.

    Uses pool averages of highlight / motion / faces / emotion / quality / energy,
    Person Tracking continuity, Emotion Detection class rates, and Wedding Knowledge
    event→phase mass.
    """
    if not shares or not analyses:
        return shares

    avg_highlight = _mean([a.scores.highlight for a in analyses])
    avg_motion = _mean([a.scores.motion for a in analyses])
    avg_emotion = _mean([a.scores.emotion for a in analyses])
    avg_faces = _mean([_clamp(a.visual.faces / 2.0) for a in analyses])
    avg_quality = _mean(
        [
            _clamp(0.6 * a.scores.highlight + 0.4 * a.scores.camera_quality)
            for a in analyses
        ]
    )
    avg_importance = _mean([a.scores.story_importance for a in analyses])
    avg_energy = _mean([a.scores.energy for a in analyses])
    avg_continuity = _mean(
        [float(getattr(getattr(a, "persons", None), "continuity_score", 0.0) or 0.0) for a in analyses]
    )
    bride_rate = _mean(
        [1.0 if getattr(getattr(a, "persons", None), "has_bride", False) else 0.0 for a in analyses]
    )
    groom_rate = _mean(
        [1.0 if getattr(getattr(a, "persons", None), "has_groom", False) else 0.0 for a in analyses]
    )
    family_rate = _mean(
        [1.0 if getattr(getattr(a, "persons", None), "has_family", False) else 0.0 for a in analyses]
    )
    guest_rate = _mean(
        [1.0 if getattr(getattr(a, "persons", None), "has_guests", False) else 0.0 for a in analyses]
    )
    couple_rate = _mean(
        [
            1.0
            if getattr(getattr(a, "persons", None), "couple_present", False)
            or (
                getattr(getattr(a, "persons", None), "has_bride", False)
                and getattr(getattr(a, "persons", None), "has_groom", False)
            )
            else 0.0
            for a in analyses
        ]
    )
    avg_happy = _mean([float(getattr(getattr(a, "emotions", None), "happy", 0.0) or 0.0) for a in analyses])
    avg_romantic = _mean(
        [float(getattr(getattr(a, "emotions", None), "romantic", 0.0) or 0.0) for a in analyses]
    )
    avg_emotional_cls = _mean(
        [float(getattr(getattr(a, "emotions", None), "emotional", 0.0) or 0.0) for a in analyses]
    )
    avg_calm = _mean([float(getattr(getattr(a, "emotions", None), "calm", 0.0) or 0.0) for a in analyses])
    avg_celebration_cls = _mean(
        [float(getattr(getattr(a, "emotions", None), "celebration", 0.0) or 0.0) for a in analyses]
    )
    avg_excited = _mean(
        [float(getattr(getattr(a, "emotions", None), "excited", 0.0) or 0.0) for a in analyses]
    )

    adj = {k: float(v) for k, v in shares.items()}

    def _boost(phase: str, factor: float) -> None:
        if phase in adj and factor > 0:
            adj[phase] = adj[phase] * (1.0 + factor)

    _boost(
        "dance",
        0.7 * avg_motion + 0.35 * avg_energy + 0.15 * guest_rate + 0.45 * avg_excited + 0.35 * avg_celebration_cls,
    )
    _boost(
        "celebration",
        0.4 * avg_energy
        + 0.25 * avg_motion
        + 0.2 * guest_rate
        + 0.55 * avg_celebration_cls
        + 0.25 * avg_happy
        + 0.2 * avg_excited,
    )
    _boost(
        "emotional",
        0.45 * avg_emotion
        + 0.2 * avg_faces
        + 0.35 * avg_continuity
        + 0.3 * couple_rate
        + 0.55 * avg_emotional_cls
        + 0.35 * avg_romantic,
    )
    _boost(
        "ceremony",
        0.35 * avg_faces
        + 0.2 * avg_emotion
        + 0.35 * couple_rate
        + 0.2 * bride_rate
        + 0.2 * groom_rate
        + 0.3 * avg_emotional_cls
        + 0.25 * avg_calm
        + 0.25 * avg_romantic,
    )
    _boost(
        "highlights",
        0.8 * avg_highlight + 0.3 * avg_importance + 0.15 * avg_continuity + 0.25 * avg_happy,
    )
    _boost("opening", 0.35 * avg_quality + 0.3 * avg_faces + 0.15 * bride_rate + 0.25 * avg_happy)
    _boost("intro", 0.3 * avg_quality + 0.25 * avg_faces + 0.15 * family_rate + 0.25 * avg_calm)
    _boost(
        "ending",
        0.25 * avg_emotion
        + 0.15 * avg_quality
        + 0.3 * couple_rate
        + 0.15 * avg_continuity
        + 0.3 * avg_emotional_cls
        + 0.25 * avg_romantic,
    )
    _boost("prep", 0.2 * avg_faces + 0.35 * family_rate + 0.45 * avg_calm)

    # Wedding Knowledge Engine — reweight arc by detected event→phase mass
    phase_mass: Dict[str, float] = defaultdict(float)
    for a in analyses:
        we = getattr(a, "wedding_event", None)
        if we is None:
            continue
        et = str(getattr(we, "event_type", "") or "")
        if not et or et == "general":
            continue
        conf = _clamp(float(getattr(we, "confidence", 0.0) or 0.0))
        imp = _clamp(float(getattr(we, "importance", 0.0) or 0.0))
        emo_w = _clamp(float(getattr(we, "emotional_weight", 0.0) or 0.0))
        weight = conf * (0.55 * imp + 0.45 * emo_w)
        primary = str(getattr(we, "story_phase", "") or "")
        if primary:
            phase_mass[primary] += weight
        for sec in list(getattr(we, "secondary_phases", None) or []):
            phase_mass[str(sec)] += 0.45 * weight
    if phase_mass:
        max_mass = max(phase_mass.values()) or 1.0
        for phase, mass in phase_mass.items():
            _boost(phase, 0.85 * (mass / max_mass))

    # Keep relative structure stable — avoid zeroing phases
    for k in adj:
        adj[k] = max(0.05 * float(shares.get(k, 0.1) or 0.1), adj[k])
    return adj


def _phase_event_metadata(
    analyses: Sequence[ClipAnalysis],
) -> Dict[str, Dict[str, object]]:
    """Aggregate Wedding Knowledge annotations into per-phase creative priors."""
    if not analyses:
        return {}

    by_phase_events: Dict[str, Counter] = defaultdict(Counter)
    by_phase_rows: Dict[str, List] = defaultdict(list)

    for a in analyses:
        we = getattr(a, "wedding_event", None)
        if we is None:
            continue
        et = str(getattr(we, "event_type", "") or "")
        if not et or et == "general":
            continue
        conf = _clamp(float(getattr(we, "confidence", 0.0) or 0.0))
        weight = conf * _clamp(float(getattr(we, "importance", 0.0) or 0.0))
        primary = str(getattr(we, "story_phase", "") or "")
        phases = [primary] if primary else []
        phases.extend(str(p) for p in (getattr(we, "secondary_phases", None) or []) if p)
        for i, phase in enumerate(phases):
            w = weight if i == 0 else 0.45 * weight
            by_phase_events[phase][et] += w
            by_phase_rows[phase].append((w, we))

    out: Dict[str, Dict[str, object]] = {}
    for phase, counter in by_phase_events.items():
        top_events = [etype for etype, _ in counter.most_common(4)]
        rows = sorted(by_phase_rows[phase], key=lambda row: row[0], reverse=True)
        if not rows:
            continue
        # Weighted vote for pacing / motion / transitions / duration from top events
        pacing_votes: Counter = Counter()
        transition_votes: Counter = Counter()
        motion_votes: Counter = Counter()
        duration_acc = 0.0
        duration_w = 0.0
        for w, we in rows[:8]:
            pacing_votes[str(getattr(we, "recommended_pacing", "medium") or "medium")] += w
            for cat in list(getattr(we, "preferred_transition_categories", None) or []):
                transition_votes[str(cat)] += w
            for motion in list(getattr(we, "preferred_camera_motion", None) or []):
                motion_votes[str(motion)] += w
            duration_acc += w * float(getattr(we, "recommended_clip_duration", 0.0) or 0.0)
            duration_w += w
        out[phase] = {
            "event_types": top_events,
            "recommended_pacing": pacing_votes.most_common(1)[0][0] if pacing_votes else "",
            "preferred_transition_categories": [c for c, _ in transition_votes.most_common(3)],
            "preferred_camera_motion": [m for m, _ in motion_votes.most_common(4)],
            "recommended_clip_duration": round(duration_acc / duration_w, 3) if duration_w else 0.0,
        }
    return out


def _music_for_phase(phase_id: str) -> List[str]:
    mapping: Dict[str, List[str]] = {
        "opening": ["intro"],
        "intro": ["intro", "verse"],
        "prep": ["verse", "pre-chorus", "bridge"],
        "ceremony": ["verse", "pre-chorus", "bridge"],
        "celebration": ["chorus", "drop", "pre-chorus"],
        "emotional": ["bridge", "verse", "outro", "pre-chorus"],
        "dance": ["chorus", "drop"],
        "highlights": ["chorus", "bridge", "drop"],
        "ending": ["outro"],
    }
    return mapping.get(phase_id, ["verse"])
