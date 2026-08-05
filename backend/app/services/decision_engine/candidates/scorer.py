"""
Candidate Scoring Engine — ranks legal edit candidates without choosing
a hard winner for the renderer.

Responsibility
--------------
Score every ``EditCandidate`` on (Phase 7 improved):

- Story Match / Story Continuity
- Person Continuity
- Emotion Match / Emotion Continuity
- Music Match / Music Phrase Alignment
- Highlight Importance
- Transition / Motion / Effect Diversity
- Visual Continuity, Style Match, Variety, Camera Stability

Apply penalties for transition / motion / effect / rhythm repetition.
Applies Cinematic Rules Engine adjustments for key wedding moments
(emotional, eye contact, hugs, ring exchange, bride entry, first dance)
by modifying scores only — never hardcoding transitions.

Returns a final score plus a detailed ``ScoreBreakdown``. Does not render,
does not call FFmpeg, and does not commit the Timeline Plan.

Public API (``score_candidate`` / ``score_candidates`` / ``score``) is unchanged.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.services.cinematic_rules.engine import CinematicRulesEngine
from app.services.shot_grammar.engine import ShotGrammarEngine
from app.services.decision_engine.candidates.models import (
    EditCandidate,
    ScoreBreakdown,
    ScoredCandidate,
)
from app.services.decision_engine.history import EditHistory, duration_band
from app.services.decision_engine.models import ClipAnalysis
from app.services.decision_engine.profiles import StyleProfile, get_profile
from app.services.decision_engine.shared.tokens import (
    AGGRESSIVE_FX as _AGGRESSIVE_FX,
    ENERGY_MOTIONS as _ENERGY_MOTIONS,
    SOFT_MOTIONS as _SOFT_MOTIONS,
)
from app.services.decision_engine.story import score_clip_for_phase

# Scorer-local transition sets (intentionally differ from EditorCritic — soft_cut in both).
_HARD_TRANSITIONS = frozenset({"hard_cut", "flash_cut", "whip_pan", "soft_cut"})
_SOFT_TRANSITIONS = frozenset({"crossfade", "dissolve", "fade_to_black", "soft_cut"})

# Positive-dimension weights (sum = 1.0) — Phase 7 expanded set
_WEIGHTS: Dict[str, float] = {
    "story_match": 0.09,
    "story_continuity": 0.08,
    "person_continuity": 0.08,
    "emotion_match": 0.08,
    "emotion_continuity": 0.07,
    "music_match": 0.08,
    "music_phrase_alignment": 0.08,
    "visual_continuity": 0.05,
    "style_match": 0.08,
    "variety": 0.04,
    "transition_diversity": 0.05,
    "motion_diversity": 0.05,
    "effect_diversity": 0.05,
    "camera_stability": 0.04,
    "highlight_importance": 0.08,
}


def _clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(value)))


def _history_recent(history: Any, kind: str, n: int = 4) -> List[str]:
    """Duck-type EditHistory / HistoryManager recent-* queries."""
    if history is None:
        return []
    method_name = {
        "transitions": "recent_transitions",
        "motions": "recent_motions",
        "effects": "recent_effects",
    }.get(kind)
    if not method_name:
        return []
    fn = getattr(history, method_name, None)
    if not callable(fn):
        return []
    try:
        return list(fn(n) or [])
    except TypeError:
        return list(fn() or [])


def _history_has_records(history: Any) -> bool:
    if history is None:
        return False
    records = getattr(history, "records", None)
    if records is not None:
        return bool(records)
    # HistoryManager
    if hasattr(history, "__len__"):
        try:
            return len(history) > 0  # type: ignore[arg-type]
        except Exception:
            pass
    if hasattr(history, "recent_records"):
        try:
            return bool(history.recent_records(1))
        except Exception:
            return False
    return bool(_history_recent(history, "transitions", 1))


class CandidateScorer:
    """Scores edit candidates with a full breakdown and repetition penalties."""

    def __init__(
        self,
        *,
        cinematic_rules: Optional[CinematicRulesEngine] = None,
        shot_grammar: Optional[ShotGrammarEngine] = None,
    ) -> None:
        self.cinematic_rules = cinematic_rules or CinematicRulesEngine()
        self.shot_grammar = shot_grammar or ShotGrammarEngine()

    def score_candidate(
        self,
        candidate: EditCandidate,
        *,
        analysis: ClipAnalysis,
        profile: StyleProfile | str,
        history: Optional[Any] = None,
        phase: str = "ceremony",
        previous_analysis: Optional[ClipAnalysis] = None,
    ) -> ScoredCandidate:
        """Score one candidate. Returns final score + detailed breakdown."""
        style = self._resolve_profile(profile)
        history = history if history is not None else EditHistory()

        story_match = self._story_match(candidate, analysis, phase)
        story_continuity = self._story_continuity(
            candidate, analysis, previous_analysis, phase
        )
        person_continuity = self._person_continuity(
            candidate, analysis, previous_analysis, phase
        )
        music_match = self._music_match(candidate, analysis, style)
        music_phrase_alignment = self._music_phrase_alignment(
            candidate, analysis, style
        )
        emotion_match = self._emotion_match(candidate, analysis, phase)
        emotion_continuity = self._emotion_continuity(
            candidate, analysis, previous_analysis
        )
        visual_continuity = self._visual_continuity(
            candidate, analysis, previous_analysis, history
        )
        style_match = self._style_match(candidate, style, phase)
        transition_diversity = self._transition_diversity(candidate, history)
        motion_diversity = self._motion_diversity(candidate, history)
        effect_diversity = self._effect_diversity(candidate, history)
        variety = self._variety(
            candidate,
            history,
            transition_diversity=transition_diversity,
            motion_diversity=motion_diversity,
            effect_diversity=effect_diversity,
        )
        camera_stability = self._camera_stability(candidate, analysis)
        highlight_importance = self._highlight_importance(candidate, analysis, phase)

        pen_transition = self._transition_repetition_penalty(candidate, history)
        pen_motion = self._motion_repetition_penalty(candidate, history)
        pen_effect = self._effect_repetition_penalty(candidate, history, style)
        pen_rhythm = self._rhythm_repetition_penalty(candidate, history)

        dims = {
            "story_match": story_match,
            "story_continuity": story_continuity,
            "person_continuity": person_continuity,
            "emotion_match": emotion_match,
            "emotion_continuity": emotion_continuity,
            "music_match": music_match,
            "music_phrase_alignment": music_phrase_alignment,
            "visual_continuity": visual_continuity,
            "style_match": style_match,
            "variety": variety,
            "transition_diversity": transition_diversity,
            "motion_diversity": motion_diversity,
            "effect_diversity": effect_diversity,
            "camera_stability": camera_stability,
            "highlight_importance": highlight_importance,
        }
        weighted_positive = sum(_WEIGHTS[k] * dims[k] for k in _WEIGHTS)
        total_penalties = pen_transition + pen_motion + pen_effect + pen_rhythm

        # Cinematic Rules Engine — score influence only (no hard-coded transitions)
        cinematic = self.cinematic_rules.adjust_score(
            candidate, analysis, phase=phase
        )
        cinematic_adj = float(cinematic.adjustment or 0.0)

        pair = self.shot_grammar.adjust_score(
            candidate,
            analysis,
            previous_analysis=previous_analysis,
            phase=phase,
        )
        pair_adj = float(pair.adjustment or 0.0)

        final_score = max(0.0, weighted_positive - total_penalties + cinematic_adj + pair_adj)

        breakdown = ScoreBreakdown(            story_match=round(story_match, 4),
            music_match=round(music_match, 4),
            emotion_match=round(emotion_match, 4),
            visual_continuity=round(visual_continuity, 4),
            style_match=round(style_match, 4),
            variety=round(variety, 4),
            camera_stability=round(camera_stability, 4),
            highlight_importance=round(highlight_importance, 4),
            story_continuity=round(story_continuity, 4),
            person_continuity=round(person_continuity, 4),
            emotion_continuity=round(emotion_continuity, 4),
            music_phrase_alignment=round(music_phrase_alignment, 4),
            transition_diversity=round(transition_diversity, 4),
            motion_diversity=round(motion_diversity, 4),
            effect_diversity=round(effect_diversity, 4),
            transition_repetition_penalty=round(pen_transition, 4),
            motion_repetition_penalty=round(pen_motion, 4),
            effect_repetition_penalty=round(pen_effect, 4),
            rhythm_repetition_penalty=round(pen_rhythm, 4),
            cinematic_rules_adjustment=round(cinematic_adj, 4),
            cinematic_rule_ids=list(cinematic.fired_rules or []),
            shot_grammar_adjustment=round(pair_adj, 4),
            shot_grammar_rule_ids=list(pair.fired_rules or []),
            weighted_positive=round(weighted_positive, 4),
            total_penalties=round(total_penalties, 4),
            final_score=round(final_score, 4),
        )
        return ScoredCandidate(
            candidate=candidate,
            final_score=breakdown.final_score,
            breakdown=breakdown,
        )

    def score_candidates(
        self,
        candidates: Sequence[EditCandidate],
        *,
        analysis: ClipAnalysis,
        profile: StyleProfile | str,
        history: Optional[Any] = None,
        phase: str = "ceremony",
        previous_analysis: Optional[ClipAnalysis] = None,
    ) -> List[ScoredCandidate]:
        """Score all candidates and return them sorted by final_score descending."""
        scored = [
            self.score_candidate(
                candidate,
                analysis=analysis,
                profile=profile,
                history=history,
                phase=phase,
                previous_analysis=previous_analysis,
            )
            for candidate in candidates
        ]
        scored.sort(key=lambda item: item.final_score, reverse=True)
        return scored

    def score(
        self,
        *,
        dimension: str,
        candidates: Sequence[Any],
        analysis: Any,
        music: Any,
        story: Any,
        profile: Any,
        history: Any,
        phase: str,
    ) -> Sequence[Tuple[Any, float]]:
        """Legacy dimension hook — prefer ``score_candidates`` for edit options.

        When ``candidates`` are ``EditCandidate`` instances, returns
        ``(candidate, final_score)`` pairs. Otherwise returns neutral weights.
        """
        if candidates and isinstance(candidates[0], EditCandidate):
            scored = self.score_candidates(
                list(candidates),
                analysis=analysis,
                profile=profile,
                history=history,
                phase=phase,
            )
            return [(item.candidate, item.final_score) for item in scored]
        return [(c, 1.0) for c in candidates]

    # ── Positive dimensions ─────────────────────────────────────

    def _story_match(
        self,
        candidate: EditCandidate,
        analysis: ClipAnalysis,
        phase: str,
    ) -> float:
        base = _clamp(score_clip_for_phase(analysis, phase))
        affinity = _clamp(analysis.story.phase_affinity.get(phase, 0.35))
        dur = candidate.duration
        if phase in ("emotional", "ceremony", "ending"):
            dur_fit = _clamp(1.0 - abs(dur - 3.5) / 3.5)
        elif phase in ("dance", "celebration", "highlights"):
            dur_fit = _clamp(1.0 - abs(dur - 1.6) / 2.0)
        else:
            dur_fit = _clamp(1.0 - abs(dur - 2.4) / 2.5)
        return _clamp(0.55 * base + 0.25 * affinity + 0.20 * dur_fit)

    def _story_continuity(
        self,
        candidate: EditCandidate,
        analysis: ClipAnalysis,
        previous: Optional[ClipAnalysis],
        phase: str,
    ) -> float:
        """Prefer edits that keep story tone flowing across adjacent clips."""
        affinity = _clamp(analysis.story.phase_affinity.get(phase, 0.35))
        if previous is None:
            return _clamp(0.55 + 0.25 * affinity + 0.1 * analysis.scores.story_importance)

        emo_d = abs(_clamp(analysis.story.emotional) - _clamp(previous.story.emotional))
        energy_d = abs(_clamp(analysis.story.energy) - _clamp(previous.story.energy))
        romantic_d = abs(_clamp(analysis.story.romantic) - _clamp(previous.story.romantic))
        similar = emo_d < 0.25 and energy_d < 0.3 and romantic_d < 0.3

        soft = candidate.transition.name in _SOFT_TRANSITIONS
        hard = candidate.transition.name in _HARD_TRANSITIONS
        score = (
            0.35
            + 0.20 * (1.0 - emo_d)
            + 0.15 * (1.0 - energy_d)
            + 0.10 * (1.0 - romantic_d)
            + 0.10 * affinity
        )
        if similar:
            score += 0.15 if soft else -0.08
            if candidate.motion.motion in _SOFT_MOTIONS:
                score += 0.06
        else:
            score += 0.12 if hard else 0.02
        return _clamp(score)

    def _person_continuity(
        self,
        candidate: EditCandidate,
        analysis: ClipAnalysis,
        previous: Optional[ClipAnalysis],
        phase: str,
    ) -> float:
        """Reward recurring people / roles across clips (project-scoped IDs)."""
        persons = getattr(analysis, "persons", None)
        continuity = _clamp(float(getattr(persons, "continuity_score", 0.0) or 0.0))
        has_bride = bool(getattr(persons, "has_bride", False))
        has_groom = bool(getattr(persons, "has_groom", False))
        couple = bool(getattr(persons, "couple_present", False)) or (has_bride and has_groom)
        curr_ids = set(getattr(persons, "person_ids", None) or [])

        score = 0.35 + 0.35 * continuity
        if couple:
            score += 0.12
        elif has_bride or has_groom:
            score += 0.06
        if phase in ("ceremony", "emotional", "ending") and (couple or has_bride or has_groom):
            score += 0.08
            if candidate.transition.name in _SOFT_TRANSITIONS:
                score += 0.05

        if previous is not None:
            prev_persons = getattr(previous, "persons", None)
            prev_ids = set(getattr(prev_persons, "person_ids", None) or [])
            if curr_ids or prev_ids:
                overlap = len(curr_ids & prev_ids) / max(1, len(curr_ids | prev_ids))
                score += 0.25 * overlap
                if overlap >= 0.5 and candidate.transition.name in _SOFT_TRANSITIONS:
                    score += 0.08
                if overlap == 0.0 and candidate.transition.name in _HARD_TRANSITIONS:
                    score += 0.05
            prev_couple = bool(getattr(prev_persons, "couple_present", False))
            if couple and prev_couple:
                score += 0.08
        return _clamp(score)

    def _music_match(
        self,
        candidate: EditCandidate,
        analysis: ClipAnalysis,
        style: StyleProfile,
    ) -> float:
        music = analysis.music
        section = str(music.section or "verse")
        strength = float(music.beat_strength or 1.0)
        hard = candidate.transition.name in _HARD_TRANSITIONS
        soft = candidate.transition.name in _SOFT_TRANSITIONS

        score = 0.5
        if music.near_drop or section == "drop" or strength >= style.hard_cut_beat_threshold:
            score += 0.35 if hard else -0.15
        elif section in ("outro", "bridge") or music.ending:
            score += 0.30 if soft else -0.10
        elif section in ("chorus",):
            score += 0.20 if hard else 0.05
        elif section == "pre-chorus":
            score += 0.15 if hard else 0.10
            score += 0.08 if candidate.motion.motion in _ENERGY_MOTIONS else 0.04
        elif section == "intro":
            score += 0.20 if soft else -0.05
        else:
            score += 0.10

        if music.phrase_boundary and candidate.effect_stack:
            score += 0.08
        if style.sync_mode == "strict" and hard:
            score += 0.08
        if style.sync_mode == "loose" and soft:
            score += 0.08
        if music.structure:
            score += 0.04

        score += 0.15 * _clamp(
            1.0 - abs(candidate.duration - style.preferred_dur) / max(0.5, style.max_dur)
        )
        return _clamp(score)

    def _music_phrase_alignment(
        self,
        candidate: EditCandidate,
        analysis: ClipAnalysis,
        style: StyleProfile,
    ) -> float:
        """Align cuts / accents with music phrase & section boundaries."""
        music = analysis.music
        section = str(music.section or "verse")
        hard = candidate.transition.name in _HARD_TRANSITIONS
        soft = candidate.transition.name in _SOFT_TRANSITIONS
        strength = float(music.beat_strength or 1.0)

        score = 0.45
        if music.phrase_boundary:
            score += 0.22
            if section in ("drop", "chorus", "pre-chorus"):
                score += 0.12 if hard else 0.04
            elif section in ("outro", "bridge", "intro"):
                score += 0.12 if soft else -0.05
            if candidate.effect_stack:
                score += 0.06
        else:
            score += 0.08

        if music.near_drop or section == "drop":
            score += 0.15 if hard else -0.08
            if candidate.motion.motion in _ENERGY_MOTIONS:
                score += 0.08

        # Prefer clip duration that fits remaining section window when known
        sec_start = float(getattr(music, "section_start", 0.0) or 0.0)
        sec_end = float(getattr(music, "section_end", 0.0) or 0.0)
        if sec_end > sec_start + 0.5:
            section_len = sec_end - sec_start
            fit = 1.0 - abs(candidate.duration - min(style.preferred_dur, section_len * 0.45)) / max(
                0.5, section_len
            )
            score += 0.12 * _clamp(fit)

        if strength >= 1.2 and hard:
            score += 0.06
        if music.ending and soft:
            score += 0.08
        return _clamp(score)

    def _emotion_match(
        self,
        candidate: EditCandidate,
        analysis: ClipAnalysis,
        phase: str,
    ) -> float:
        emo = getattr(analysis, "emotions", None)
        happy = _clamp(float(getattr(emo, "happy", 0.0) or 0.0))
        romantic = _clamp(
            float(getattr(emo, "romantic", 0.0) or analysis.story.romantic or 0.0)
        )
        emotional = _clamp(
            float(getattr(emo, "emotional", 0.0) or analysis.scores.emotion or 0.0)
        )
        calm = _clamp(float(getattr(emo, "calm", 0.0) or 0.0))
        celebration = _clamp(
            float(getattr(emo, "celebration", 0.0) or analysis.story.celebration or 0.0)
        )
        excited = _clamp(float(getattr(emo, "excited", 0.0) or 0.0))
        energy = _clamp(analysis.scores.energy)

        soft_motion = candidate.motion.motion in _SOFT_MOTIONS
        energy_motion = candidate.motion.motion in _ENERGY_MOTIONS
        soft_trans = candidate.transition.name in _SOFT_TRANSITIONS
        has_aggressive_fx = any(fx in _AGGRESSIVE_FX for fx in candidate.effect_stack)

        soft_need = max(emotional, romantic, calm)
        energy_need = max(celebration, excited, energy * 0.7)
        dominant = str(getattr(emo, "dominant", "") or "")
        if not dominant and emo is not None:
            scores = {
                "happy": happy,
                "romantic": romantic,
                "emotional": emotional,
                "calm": calm,
                "celebration": celebration,
                "excited": excited,
            }
            dominant = max(scores, key=scores.get)

        score = 0.35
        if soft_need >= 0.5 or dominant in ("emotional", "romantic", "calm") or phase in (
            "emotional",
            "ceremony",
        ):
            score += 0.22 if soft_motion else -0.12
            score += 0.18 if soft_trans else -0.08
            score += -0.18 if has_aggressive_fx else 0.10
            if candidate.speed < 0.95:
                score += 0.12
            score += 0.08 * soft_need
        elif energy_need >= 0.5 or dominant in ("celebration", "excited") or phase in (
            "dance",
            "celebration",
        ):
            score += 0.22 if energy_motion else -0.08
            score += -0.05 if soft_trans and soft_need < 0.35 else 0.08
            score += 0.10 if has_aggressive_fx else 0.0
            if candidate.speed < 0.95:
                score -= 0.15
            score += 0.08 * energy_need
        elif happy >= 0.45 or dominant == "happy":
            score += 0.12 if soft_motion or energy_motion else 0.05
            score += 0.08 if not has_aggressive_fx else 0.02
            score += 0.10 * happy
        else:
            score += 0.12

        if phase in ("emotional", "ceremony") and max(emotional, romantic, calm) >= 0.4:
            score += 0.08
        if phase in ("dance", "celebration") and max(celebration, excited) >= 0.4:
            score += 0.08
        if phase in ("opening", "highlights") and happy >= 0.45:
            score += 0.05
        return _clamp(score)

    def _emotion_continuity(
        self,
        candidate: EditCandidate,
        analysis: ClipAnalysis,
        previous: Optional[ClipAnalysis],
    ) -> float:
        """Keep emotional tone continuous; soft joins when neighbors match."""
        emo = getattr(analysis, "emotions", None)
        if previous is None:
            conf = _clamp(float(getattr(emo, "confidence", 0.0) or analysis.scores.emotion or 0.0))
            return _clamp(0.55 + 0.25 * conf)

        prev_emo = getattr(previous, "emotions", None)
        keys = ("happy", "romantic", "emotional", "calm", "celebration", "excited")

        def _vec(obj: Any, story_obj: Any, scores_obj: Any) -> List[float]:
            vals = [float(getattr(obj, k, 0.0) or 0.0) for k in keys]
            if sum(vals) <= 1e-6:
                scalar = _clamp(float(getattr(scores_obj, "emotion", 0.0) or 0.0))
                return [
                    scalar,
                    _clamp(float(getattr(story_obj, "romantic", 0.0) or 0.0)),
                    scalar,
                    max(0.0, 0.5 - scalar),
                    _clamp(float(getattr(story_obj, "celebration", 0.0) or 0.0)),
                    _clamp(float(getattr(scores_obj, "energy", 0.0) or 0.0)),
                ]
            return vals

        curr = _vec(emo, analysis.story, analysis.scores)
        prev = _vec(prev_emo, previous.story, previous.scores)
        # Cosine-like similarity via L1 distance
        dist = sum(abs(a - b) for a, b in zip(curr, prev)) / max(1, len(keys))
        similar = dist < 0.22

        soft = candidate.transition.name in _SOFT_TRANSITIONS
        hard = candidate.transition.name in _HARD_TRANSITIONS
        score = 0.4 + 0.45 * (1.0 - _clamp(dist / 0.6))
        if similar:
            score += 0.12 if soft else -0.08
        else:
            score += 0.10 if hard else 0.0

        curr_dom = str(getattr(emo, "dominant", "") or "")
        prev_dom = str(getattr(prev_emo, "dominant", "") or "")
        if curr_dom and prev_dom and curr_dom == prev_dom:
            score += 0.1
        return _clamp(score)

    def _visual_continuity(
        self,
        candidate: EditCandidate,
        analysis: ClipAnalysis,
        previous: Optional[ClipAnalysis],
        history: Any,
    ) -> float:
        """Prefer smooth joins when adjacent footage is similar; punchier when different."""
        if previous is None:
            return 0.7

        motion_delta = abs(_clamp(analysis.scores.motion) - _clamp(previous.scores.motion))
        emotion_delta = abs(_clamp(analysis.scores.emotion) - _clamp(previous.scores.emotion))
        type_same = (analysis.visual.scene_type or "") == (previous.visual.scene_type or "")
        similar = type_same and motion_delta < 0.25 and emotion_delta < 0.3

        soft_trans = candidate.transition.name in _SOFT_TRANSITIONS
        hard_trans = candidate.transition.name in _HARD_TRANSITIONS
        soft_motion = candidate.motion.motion in _SOFT_MOTIONS
        recent_motions = _history_recent(history, "motions", 1)

        if similar:
            score = 0.55 + (0.30 if soft_trans else -0.15) + (0.10 if soft_motion else 0.0)
        else:
            score = 0.50 + (0.25 if hard_trans else 0.05)
            if recent_motions and candidate.motion.motion == recent_motions[-1]:
                score -= 0.15
        return _clamp(score)

    def _style_match(
        self,
        candidate: EditCandidate,
        style: StyleProfile,
        phase: str,
    ) -> float:
        score = 0.35
        if candidate.motion.motion in style.motion_palette:
            score += 0.25
        legal_fx = {
            t.strip().lower()
            for t in style.effect_palette
            if t and str(t).strip().lower() not in ("", "none")
        }
        if not candidate.effect_stack:
            score += 0.03 if style.id in ("romantic", "luxury_wedding", "emotional", "documentary") else 0.04
        elif all(fx in legal_fx for fx in candidate.effect_stack):
            score += 0.22

        lo, hi = style.motion_intensity
        if lo - 0.05 <= candidate.motion.intensity <= hi + 0.05:
            score += 0.12

        if style.min_dur - 0.05 <= candidate.duration <= style.max_dur + 0.05:
            score += 0.12
        if not style.allow_per_clip_grade:
            if candidate.color_grade.look in (style.grade_look, "none") or (
                style.grade_strength <= 0.05 and candidate.color_grade.look == "none"
            ):
                score += 0.08
        else:
            score += 0.08

        if style.soft_crossfade >= 0.7 and candidate.transition.name in _SOFT_TRANSITIONS:
            score += 0.08
        if style.soft_crossfade <= 0.2 and candidate.transition.name in _HARD_TRANSITIONS:
            score += 0.08
        return _clamp(score)

    def _transition_diversity(self, candidate: EditCandidate, history: Any) -> float:
        recent = _history_recent(history, "transitions", 5)
        if not recent:
            return 0.85
        score = 1.0
        if candidate.transition.name == recent[-1]:
            score -= 0.55
        elif candidate.transition.name in recent:
            score -= 0.22 * recent.count(candidate.transition.name)
        else:
            score += 0.05
        return _clamp(score)

    def _motion_diversity(self, candidate: EditCandidate, history: Any) -> float:
        recent = _history_recent(history, "motions", 5)
        if not recent:
            return 0.85
        score = 1.0
        if candidate.motion.motion == recent[-1]:
            score -= 0.55
        elif candidate.motion.motion in recent:
            score -= 0.20 * recent.count(candidate.motion.motion)
        else:
            score += 0.05
        return _clamp(score)

    def _effect_diversity(self, candidate: EditCandidate, history: Any) -> float:
        recent = _history_recent(history, "effects", 5)
        if not recent:
            return 0.8 if candidate.effect_stack else 0.75
        if not candidate.effect_stack:
            # Clean frame is diverse when recent clips were FX-heavy
            return _clamp(0.55 + 0.08 * min(4, len(set(recent))))
        overlap = set(candidate.effect_stack) & set(recent)
        score = 1.0 - 0.28 * len(overlap)
        if not overlap:
            score += 0.08
        return _clamp(score)

    def _variety(
        self,
        candidate: EditCandidate,
        history: Any,
        *,
        transition_diversity: Optional[float] = None,
        motion_diversity: Optional[float] = None,
        effect_diversity: Optional[float] = None,
    ) -> float:
        """Aggregate variety — blends Phase 7 diversity dims for API compat."""
        td = (
            transition_diversity
            if transition_diversity is not None
            else self._transition_diversity(candidate, history)
        )
        md = (
            motion_diversity
            if motion_diversity is not None
            else self._motion_diversity(candidate, history)
        )
        ed = (
            effect_diversity
            if effect_diversity is not None
            else self._effect_diversity(candidate, history)
        )
        base = 0.4 * td + 0.35 * md + 0.25 * ed

        # Mild duration-band variety when EditHistory is available
        if isinstance(history, EditHistory) and history.records:
            band = duration_band(candidate.duration)
            if history.records[-1].duration_band == band:
                base -= 0.08 * min(3, history.consecutive_duration_band_streak()) / 3.0
        return _clamp(base)

    def _camera_stability(
        self,
        candidate: EditCandidate,
        analysis: ClipAnalysis,
    ) -> float:
        stability = _clamp(analysis.visual.stability)
        intensity = float(candidate.motion.intensity or 1.0)
        aggressive = candidate.motion.motion in {"punch_zoom", "dynamic_zoom"} or any(
            fx in _AGGRESSIVE_FX for fx in candidate.effect_stack
        )

        if stability >= 0.65:
            score = 0.75 + (0.1 if not aggressive else 0.05)
        elif stability >= 0.4:
            score = 0.55 + (0.15 if candidate.motion.motion in _SOFT_MOTIONS else -0.1)
            if intensity > 1.35:
                score -= 0.15
        else:
            score = 0.35 + (0.25 if candidate.motion.motion in _SOFT_MOTIONS else -0.2)
            if aggressive:
                score -= 0.25
            if intensity > 1.2:
                score -= 0.15
        return _clamp(score)

    def _highlight_importance(
        self,
        candidate: EditCandidate,
        analysis: ClipAnalysis,
        phase: str,
    ) -> float:
        highlight = _clamp(analysis.scores.highlight)
        importance = _clamp(analysis.scores.story_importance)
        emo_peak = 0.0
        emo = getattr(analysis, "emotions", None)
        if emo is not None:
            emo_peak = max(
                float(getattr(emo, "happy", 0.0) or 0.0),
                float(getattr(emo, "emotional", 0.0) or 0.0),
                float(getattr(emo, "celebration", 0.0) or 0.0),
                float(getattr(emo, "excited", 0.0) or 0.0),
            )
        persons = getattr(analysis, "persons", None)
        person_boost = _clamp(float(getattr(persons, "continuity_score", 0.0) or 0.0))

        base = _clamp(0.45 * highlight + 0.30 * importance + 0.15 * emo_peak + 0.10 * person_boost)

        if base >= 0.65:
            if candidate.motion.motion in _ENERGY_MOTIONS or candidate.effect_stack:
                base = _clamp(base + 0.1)
        else:
            if any(fx in _AGGRESSIVE_FX for fx in candidate.effect_stack):
                base = _clamp(base - 0.15)
        if phase == "highlights":
            base = _clamp(base + 0.1)
        return base

    # ── Penalties ───────────────────────────────────────────────

    def _transition_repetition_penalty(
        self,
        candidate: EditCandidate,
        history: Any,
    ) -> float:
        recent = _history_recent(history, "transitions", 4)
        if not recent:
            return 0.0
        if candidate.transition.name != recent[-1]:
            count = sum(1 for t in recent if t == candidate.transition.name)
            return 0.04 * count if count >= 2 else 0.0
        streak = 1
        for name in reversed(recent[:-1]):
            if name == candidate.transition.name:
                streak += 1
            else:
                break
        if isinstance(history, EditHistory):
            streak = max(streak, history.consecutive_transition_streak())
        return _clamp(0.12 + 0.08 * streak, 0.0, 0.45)

    def _motion_repetition_penalty(
        self,
        candidate: EditCandidate,
        history: Any,
    ) -> float:
        recent = _history_recent(history, "motions", 4)
        if not recent:
            return 0.0
        if candidate.motion.motion == recent[-1]:
            return 0.22
        count = sum(1 for m in recent if m == candidate.motion.motion)
        if count >= 2:
            return 0.10 * count
        return 0.0

    def _effect_repetition_penalty(
        self,
        candidate: EditCandidate,
        history: Any,
        style: StyleProfile,
    ) -> float:
        if not candidate.effect_stack:
            return 0.0
        penalty = 0.0
        recent = set(_history_recent(history, "effects", 4))
        for fx in candidate.effect_stack:
            if fx in recent:
                penalty += 0.12
            cap = style.effect_caps.get(fx)
            if cap is not None and isinstance(history, EditHistory) and history.effect_fraction(fx) >= cap:
                penalty += 0.18
        return min(0.5, penalty)

    def _rhythm_repetition_penalty(
        self,
        candidate: EditCandidate,
        history: Any,
    ) -> float:
        if not isinstance(history, EditHistory) or not history.records:
            return 0.0
        penalty = 0.0
        band = duration_band(candidate.duration)
        streak = history.consecutive_duration_band_streak()
        if history.records[-1].duration_band == band:
            penalty += 0.06 + 0.05 * max(0, streak - 1)

        last_speed = history.records[-1].playback_speed
        if abs(last_speed - candidate.speed) < 0.02 and candidate.speed < 0.95:
            penalty += 0.12
        elif abs(last_speed - candidate.speed) < 0.02 and streak >= 2:
            penalty += 0.04
        return min(0.4, penalty)

    def _resolve_profile(self, profile: StyleProfile | str) -> StyleProfile:
        if isinstance(profile, StyleProfile):
            return profile
        return get_profile(str(profile))
