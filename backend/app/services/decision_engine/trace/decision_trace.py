"""
Decision Trace — audit log for creative choices.

Responsibility
--------------
Record, per clip slot:

- chosen transition / motion / effects / duration / grade
- key score or weight summaries (when available)
- anti-repetition vetoes / penalties applied
- human-readable reason codes explaining *why* each choice won

The trace is persisted beside the Timeline Plan for debugging, QA, and
future learning. It must not alter decisions after commit and must not
be consulted by the renderer as a source of new creative intent.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence


class DecisionTrace:
    """Append-only creative decision audit log with full why-explanations."""

    def __init__(self) -> None:
        self.entries: List[Dict[str, Any]] = []

    def append(
        self,
        *,
        index: int,
        clip_id: str,
        phase: str,
        decision: Any,
        reasons: Optional[Dict[str, Any]] = None,
        vetoes: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Record one committed clip decision and its explanations."""
        entry: Dict[str, Any] = {
            "index": int(index),
            "clip_id": str(clip_id),
            "phase": str(phase),
            "decision": _safe_dict(decision),
            "reasons": dict(reasons or {}),
            "vetoes": list(vetoes or []),
        }
        self.entries.append(entry)
        return entry

    def record_slot(
        self,
        *,
        index: int,
        clip_id: str,
        source_clip_id: str,
        phase: str,
        analysis: Any,
        profile: Any,
        candidate: Any,
        adjusted: Any,
        music_section: str,
        duration: float,
        snapped: bool = False,
        beat_offset: float = 0.0,
        regenerated: bool = False,
        runners_up: Optional[Sequence[Any]] = None,
    ) -> Dict[str, Any]:
        """
        Build and append a rich trace entry for one orchestrator slot commit.

        Explains transition, motion, duration, effects, and color grade using
        story / music / highlight / style / candidate / anti-repetition context.
        """
        cand = candidate
        adj = adjusted
        breakdown = None
        scored = getattr(adj, "scored", None) if adj is not None else None
        if scored is not None:
            breakdown = getattr(scored, "breakdown", None)

        original_score = float(getattr(adj, "original_score", 0.0) or 0.0)
        final_score = float(getattr(adj, "adjusted_score", original_score) or 0.0)
        anti = getattr(adj, "adjustment", None)
        anti_dict = anti.to_dict() if anti is not None and hasattr(anti, "to_dict") else {}

        story_ctx = _story_context(analysis, phase)
        music_ctx = _music_context(analysis, music_section)
        highlight_ctx = _highlight_context(analysis)
        style_ctx = _style_context(profile)
        score_ctx = _candidate_score_context(breakdown, original_score, final_score)
        anti_ctx = _anti_repetition_context(anti_dict)

        transition = getattr(cand, "transition", None)
        motion = getattr(cand, "motion", None)
        effects = list(getattr(cand, "effect_stack", None) or [])
        grade = getattr(cand, "color_grade", None)
        speed = float(getattr(cand, "speed", 1.0) or 1.0)

        why = {
            "transition": _why_transition(
                transition, analysis, profile, phase, music_section, is_first=(index == 0)
            ),
            "motion": _why_motion(motion, analysis, profile, phase, highlight_ctx),
            "duration": _why_duration(
                duration, analysis, profile, phase, snapped=snapped, beat_offset=beat_offset
            ),
            "effect": _why_effect(effects, analysis, profile, phase, music_section),
            "color_grade": _why_color_grade(grade, profile, phase),
        }

        decision = {
            "transition": getattr(transition, "name", None),
            "transition_category": getattr(transition, "category", None),
            "transition_duration_sec": getattr(transition, "duration_sec", None),
            "motion": getattr(motion, "motion", None),
            "motion_intensity": getattr(motion, "intensity", None),
            "effects": effects,
            "duration": float(duration),
            "speed": speed,
            "color_grade": _grade_dict(grade),
        }

        reasons = {
            "why": why,
            "story_context": story_ctx,
            "music_context": music_ctx,
            "highlight_score": highlight_ctx,
            "style_profile": style_ctx,
            "candidate_score": score_ctx,
            "anti_repetition_penalties": anti_ctx,
            "final_decision_score": round(final_score, 4),
            "summary": _summary_lines(why, final_score, phase),
        }

        vetoes = list(anti_dict.get("reasons") or [])
        if runners_up:
            reasons["runners_up"] = [
                {
                    "candidate_id": getattr(getattr(r, "candidate", None), "candidate_id", None),
                    "original_score": round(float(getattr(r, "original_score", 0.0) or 0.0), 4),
                    "adjusted_score": round(float(getattr(r, "adjusted_score", 0.0) or 0.0), 4),
                }
                for r in list(runners_up)[:3]
            ]

        entry = self.append(
            index=index,
            clip_id=clip_id,
            phase=phase,
            decision=decision,
            reasons=reasons,
            vetoes=vetoes,
        )
        # Flat fields kept for backward-compatible consumers of older traces
        entry.update(
            {
                "source_clip_id": source_clip_id,
                "music_section": music_section,
                "transition": decision["transition"],
                "motion": decision["motion"],
                "effects": effects,
                "duration": float(duration),
                "speed": speed,
                "color_grade": decision["color_grade"],
                "original_score": round(original_score, 4),
                "adjusted_score": round(final_score, 4),
                "final_decision_score": round(final_score, 4),
                "anti_repetition": anti_dict,
                "anti_repetition_penalties": anti_ctx,
                "story_context": story_ctx,
                "music_context": music_ctx,
                "highlight_score": highlight_ctx,
                "style_profile": style_ctx,
                "candidate_score": score_ctx,
                "why": why,
                "snapped": bool(snapped),
                "beat_offset": round(float(beat_offset or 0.0), 4),
                "regenerated": bool(regenerated),
            }
        )
        return entry

    def to_list(self) -> List[Dict[str, Any]]:
        """Return a serializable list of trace entries."""
        return list(self.entries)

    def clear(self) -> None:
        """Reset the in-memory trace (e.g. before a new plan run)."""
        self.entries.clear()

    def to_dict(self) -> Dict[str, Any]:
        """Document wrapper suitable for decision_trace.json persistence."""
        return {
            "schema": "decision_trace.v2",
            "entry_count": len(self.entries),
            "trace": self.to_list(),
        }


# ── Context builders ────────────────────────────────────────────


def _story_context(analysis: Any, phase: str) -> Dict[str, Any]:
    story = getattr(analysis, "story", None)
    scores = getattr(analysis, "scores", None)
    affinity = dict(getattr(story, "phase_affinity", None) or {})
    return {
        "phase": phase,
        "phase_affinity": round(float(affinity.get(phase, 0.0) or 0.0), 4),
        "emotional": round(float(getattr(story, "emotional", 0.0) or 0.0), 4),
        "energy": round(float(getattr(story, "energy", 0.0) or 0.0), 4),
        "romantic": round(float(getattr(story, "romantic", 0.0) or 0.0), 4),
        "celebration": round(float(getattr(story, "celebration", 0.0) or 0.0), 4),
        "dramatic": round(float(getattr(story, "dramatic", 0.0) or 0.0), 4),
        "story_importance": round(float(getattr(scores, "story_importance", 0.0) or 0.0), 4),
    }


def _music_context(analysis: Any, music_section: str) -> Dict[str, Any]:
    music = getattr(analysis, "music", None)
    return {
        "section": music_section or getattr(music, "section", "verse"),
        "bpm": float(getattr(music, "bpm", 100.0) or 100.0),
        "beat_strength": round(float(getattr(music, "beat_strength", 1.0) or 1.0), 4),
        "near_drop": bool(getattr(music, "near_drop", False)),
        "phrase_boundary": bool(getattr(music, "phrase_boundary", False)),
        "ending": bool(getattr(music, "ending", False)),
    }


def _highlight_context(analysis: Any) -> Dict[str, Any]:
    scores = getattr(analysis, "scores", None)
    visual = getattr(analysis, "visual", None)
    return {
        "highlight": round(float(getattr(scores, "highlight", 0.0) or 0.0), 4),
        "motion": round(float(getattr(scores, "motion", 0.0) or 0.0), 4),
        "emotion": round(float(getattr(scores, "emotion", 0.0) or 0.0), 4),
        "smile": round(float(getattr(scores, "smile", 0.0) or 0.0), 4),
        "faces": int(getattr(visual, "faces", 0) or 0),
        "camera_quality": round(float(getattr(scores, "camera_quality", 0.0) or 0.0), 4),
        "confidence": round(float(getattr(analysis, "confidence", 0.0) or 0.0), 4),
        "labels": list(getattr(analysis, "labels", None) or []),
    }


def _style_context(profile: Any) -> Dict[str, Any]:
    return {
        "profile_id": getattr(profile, "id", None),
        "sync_mode": getattr(profile, "sync_mode", None),
        "soft_crossfade": getattr(profile, "soft_crossfade", None),
        "grade_look": getattr(profile, "grade_look", None),
        "grade_strength": getattr(profile, "grade_strength", None),
        "min_dur": getattr(profile, "min_dur", None),
        "preferred_dur": getattr(profile, "preferred_dur", None),
        "max_dur": getattr(profile, "max_dur", None),
        "transition_categories": list(getattr(profile, "transition_categories", None) or []),
        "motion_palette": list(getattr(profile, "motion_palette", None) or [])[:8],
        "effect_palette": list(getattr(profile, "effect_palette", None) or [])[:8],
    }


def _candidate_score_context(
    breakdown: Any,
    original_score: float,
    final_score: float,
) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "original_score": round(float(original_score), 4),
        "final_score_before_anti_rep": round(float(original_score), 4),
        "final_decision_score": round(float(final_score), 4),
    }
    if breakdown is None:
        return out
    if hasattr(breakdown, "to_dict"):
        out["breakdown"] = breakdown.to_dict()
    else:
        out["breakdown"] = _safe_dict(breakdown)
    return out


def _anti_repetition_context(anti_dict: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "transition_penalty": round(float(anti_dict.get("transition_penalty") or 0.0), 4),
        "motion_penalty": round(float(anti_dict.get("motion_penalty") or 0.0), 4),
        "effect_penalty": round(float(anti_dict.get("effect_penalty") or 0.0), 4),
        "pacing_penalty": round(float(anti_dict.get("pacing_penalty") or 0.0), 4),
        "distribution_penalty": round(float(anti_dict.get("distribution_penalty") or 0.0), 4),
        "diversity_bonus": round(float(anti_dict.get("diversity_bonus") or 0.0), 4),
        "distribution_bonus": round(float(anti_dict.get("distribution_bonus") or 0.0), 4),
        "total_delta": round(float(anti_dict.get("total_delta") or 0.0), 4),
        "reasons": list(anti_dict.get("reasons") or []),
    }


# ── Why helpers ─────────────────────────────────────────────────


def _why_transition(
    transition: Any,
    analysis: Any,
    profile: Any,
    phase: str,
    music_section: str,
    *,
    is_first: bool,
) -> Dict[str, Any]:
    name = getattr(transition, "name", "hard_cut")
    category = getattr(transition, "category", "")
    dur = float(getattr(transition, "duration_sec", 0.0) or 0.0)
    soft = float(getattr(profile, "soft_crossfade", 0.5) or 0.5)
    codes: List[str] = []
    text: List[str] = []

    if is_first:
        codes.append("first_clip_noop_or_soft_open")
        text.append("Opening slot — transition chosen for a clean start.")
    if category:
        codes.append(f"style_category:{category}")
        text.append(f"Style profile prefers '{category}' transitions.")
    if soft >= 0.6 and name in ("crossfade", "dissolve", "fade_to_black"):
        codes.append("soft_crossfade_prior")
        text.append(f"High soft_crossfade prior ({soft:.2f}) favors a soft join ({name}).")
    if soft <= 0.25 and name in ("hard_cut", "flash_cut", "whip_pan"):
        codes.append("hard_cut_prior")
        text.append("Low soft_crossfade prior favors a hard/energetic cut.")
    if music_section in ("chorus", "drop") and name in ("hard_cut", "flash_cut", "whip_pan"):
        codes.append("music_energy_cut")
        text.append(f"Music section '{music_section}' supports an energetic cut.")
    if phase in ("emotional", "ceremony", "ending") and name in (
        "crossfade",
        "dissolve",
        "fade_to_black",
    ):
        codes.append("phase_soft_join")
        text.append(f"Story phase '{phase}' prefers a softer transition.")
    if not text:
        text.append(f"Selected '{name}' as the best-scoring legal transition for this slot.")

    return {
        "choice": name,
        "category": category,
        "duration_sec": dur,
        "codes": codes,
        "explanation": " ".join(text),
    }


def _why_motion(
    motion: Any,
    analysis: Any,
    profile: Any,
    phase: str,
    highlight_ctx: Dict[str, Any],
) -> Dict[str, Any]:
    name = getattr(motion, "motion", "hold")
    intensity = float(getattr(motion, "intensity", 1.0) or 1.0)
    palette = list(getattr(profile, "motion_palette", None) or [])
    codes: List[str] = []
    text: List[str] = []

    if name in palette:
        codes.append("in_style_motion_palette")
        text.append(f"'{name}' is in the style motion palette.")
    motion_score = float(highlight_ctx.get("motion") or 0.0)
    if motion_score >= 0.45 and name not in ("hold", "soft_drift"):
        codes.append("highlight_motion_energy")
        text.append(f"Highlight motion score {motion_score:.2f} supports active camera motion.")
    if motion_score < 0.25 and name in ("hold", "soft_drift", "gentle_zoom", "slow_zoom"):
        codes.append("low_motion_stable_cam")
        text.append("Low subject motion favors a calmer camera treatment.")
    if phase in ("dance", "celebration") and name not in ("hold",):
        codes.append("phase_energy_motion")
        text.append(f"Phase '{phase}' biases toward more dynamic motion.")
    if phase in ("emotional", "ceremony") and name in (
        "hold",
        "soft_drift",
        "gentle_zoom",
        "slow_zoom",
    ):
        codes.append("phase_soft_motion")
        text.append(f"Phase '{phase}' biases toward gentle motion.")
    if not text:
        text.append(f"Selected '{name}' (intensity {intensity:.2f}) as best-scoring motion.")

    return {
        "choice": name,
        "intensity": round(intensity, 3),
        "codes": codes,
        "explanation": " ".join(text),
    }


def _why_duration(
    duration: float,
    analysis: Any,
    profile: Any,
    phase: str,
    *,
    snapped: bool,
    beat_offset: float,
) -> Dict[str, Any]:
    mn = float(getattr(profile, "min_dur", 1.5) or 1.5)
    pref = float(getattr(profile, "preferred_dur", 2.5) or 2.5)
    mx = float(getattr(profile, "max_dur", 4.0) or 4.0)
    src = float(getattr(analysis, "duration", duration) or duration)
    codes: List[str] = [f"profile_bounds:{mn}-{mx}", f"preferred:{pref}"]
    text: List[str] = [
        f"Duration {duration:.2f}s sits within style bounds [{mn:.2f}, {mx:.2f}] (preferred {pref:.2f}s)."
    ]
    if phase in ("emotional", "ceremony", "ending"):
        codes.append("phase_longer_bias")
        text.append(f"Phase '{phase}' tends toward longer holds.")
    if phase in ("dance", "highlights", "celebration"):
        codes.append("phase_shorter_bias")
        text.append(f"Phase '{phase}' tends toward shorter, punchier clips.")
    if snapped:
        codes.append("beat_snapped")
        text.append(
            f"End snapped to the beat grid (offset {beat_offset:+.3f}s) per sync_mode."
        )
    if duration >= src - 0.05:
        codes.append("source_length_cap")
        text.append("Capped by available source media length.")
    return {
        "choice_sec": round(float(duration), 3),
        "codes": codes,
        "explanation": " ".join(text),
    }


def _why_effect(
    effects: Sequence[str],
    analysis: Any,
    profile: Any,
    phase: str,
    music_section: str,
) -> Dict[str, Any]:
    fx = [str(x) for x in (effects or []) if str(x).strip()]
    palette = [
        str(t).strip().lower()
        for t in (getattr(profile, "effect_palette", None) or [])
        if str(t).strip().lower() not in ("", "none")
    ]
    caps = dict(getattr(profile, "effect_caps", None) or {})
    codes: List[str] = []
    text: List[str] = []

    if not fx:
        codes.append("clean_frame")
        text.append("No effect stack — clean frame scored best for this slot.")
    else:
        for name in fx:
            if name in palette:
                codes.append(f"palette:{name}")
            if name in caps:
                codes.append(f"cap_ok:{name}:{caps[name]}")
        text.append(f"Effect stack {fx} is style-legal and scored well for phase '{phase}'.")
        if music_section in ("chorus", "drop") and any(
            x in ("flash_white", "zoom_blur", "shake") for x in fx
        ):
            codes.append("music_energy_fx")
            text.append(f"Music '{music_section}' supports punchier accents.")
        if phase in ("emotional", "ceremony") and any(
            x in ("soft_glow", "light_leak", "vignette_soft", "blur_ramp") for x in fx
        ):
            codes.append("phase_soft_fx")
            text.append(f"Phase '{phase}' favors softer atmospheric FX.")
    highlight = float(getattr(getattr(analysis, "scores", None), "highlight", 0.0) or 0.0)
    if highlight >= 0.65 and fx:
        codes.append("highlight_accent")
        text.append(f"High highlight score ({highlight:.2f}) supports a light accent.")

    return {
        "choice": fx,
        "codes": codes,
        "explanation": " ".join(text),
    }


def _why_color_grade(grade: Any, profile: Any, phase: str) -> Dict[str, Any]:
    look = getattr(grade, "look", "none")
    strength = float(getattr(grade, "strength", 0.0) or 0.0)
    scope = getattr(grade, "scope", "none")
    profile_look = getattr(profile, "grade_look", "none")
    profile_strength = float(getattr(profile, "grade_strength", 0.0) or 0.0)
    codes: List[str] = []
    text: List[str] = []

    if look in ("", "none") or strength <= 0.05:
        codes.append("grade_none_or_deferred")
        text.append("No per-clip grade (none/deferred) — timeline look may still apply.")
    else:
        codes.append(f"look:{look}")
        text.append(f"Grade look '{look}' at strength {strength:.2f} (scope={scope}).")
        if look == profile_look:
            codes.append("matches_style_grade_look")
            text.append(f"Matches style profile grade_look '{profile_look}'.")
        if abs(strength - profile_strength) < 0.15:
            codes.append("near_style_grade_strength")
            text.append("Strength is near the style profile grade_strength.")
    if phase in ("emotional", "ending") and look not in ("", "none"):
        codes.append("phase_grade_ok")
        text.append(f"Phase '{phase}' tolerates a gentle grade accent.")

    return {
        "choice": look,
        "strength": round(strength, 3),
        "scope": scope,
        "codes": codes,
        "explanation": " ".join(text),
    }


def _summary_lines(why: Dict[str, Any], final_score: float, phase: str) -> List[str]:
    return [
        f"phase={phase} final_score={final_score:.3f}",
        f"transition: {why['transition'].get('explanation')}",
        f"motion: {why['motion'].get('explanation')}",
        f"duration: {why['duration'].get('explanation')}",
        f"effect: {why['effect'].get('explanation')}",
        f"color_grade: {why['color_grade'].get('explanation')}",
    ]


def _grade_dict(grade: Any) -> Dict[str, Any]:
    if grade is None:
        return {"look": "none", "strength": 0.0, "scope": "none"}
    if hasattr(grade, "model_dump"):
        return grade.model_dump(mode="json")
    return {
        "look": getattr(grade, "look", "none"),
        "strength": getattr(grade, "strength", 0.0),
        "scope": getattr(grade, "scope", "none"),
    }


def _safe_dict(value: Any) -> Any:
    if value is None:
        return None
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, dict):
        return value
    return value
