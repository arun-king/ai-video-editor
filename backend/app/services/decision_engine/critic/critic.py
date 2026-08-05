"""
Editor Critic — post-plan quality review (Phase 8 improved).

Responsibility
--------------
Inspect a finished ``TimelinePlan`` and detect:

- Transition repetition
- Motion repetition
- Effect repetition
- Poor pacing
- Weak emotional flow
- Weak music synchronization
- Story inconsistencies

Produce a quality score, issues, suggestions, and **segment-scoped** clip ids
to regenerate. Never regenerates the entire timeline by itself; the
Orchestrator only re-decides flagged slots. Never renders / never calls FFmpeg.
"""

from __future__ import annotations

from collections import Counter
from typing import Dict, List, Optional, Sequence, Set, Tuple

from app.services.decision_engine.critic.models import (
    CriticIssue,
    CriticReport,
    CriticSuggestion,
    DimensionScore,
    RegenSegment,
)
from app.services.decision_engine.profiles import StyleProfile, get_profile
from app.services.decision_engine.shared.tokens import (
    AGGRESSIVE_FX as _AGGRESSIVE_FX,
    ENERGY_MOTIONS as _ENERGY_MOTIONS,
    SOFT_MOTIONS as _SOFT_MOTIONS,
)
from app.services.decision_engine.timeline_plan.models import TimelineClipPlan, TimelinePlan

_WEIGHTS: Dict[str, float] = {
    "story_pacing": 0.16,
    "music_synchronization": 0.18,
    "transition_diversity": 0.14,
    "motion_diversity": 0.14,
    "effect_density": 0.12,
    "emotional_consistency": 0.14,
    "visual_continuity": 0.12,
}

_SOFT_PHASES = frozenset({"emotional", "ceremony", "ending", "opening", "prep"})
_ENERGY_PHASES = frozenset({"dance", "celebration", "highlights"})
# Critic-local transition sets (intentionally differ from CandidateScorer).
_SOFT_TRANSITIONS = frozenset({"crossfade", "dissolve", "fade_to_black", "soft_cut", "none"})
_HARD_TRANSITIONS = frozenset({"hard_cut", "flash_cut", "whip_pan"})

_STORY_MUSIC: Dict[str, Set[str]] = {
    "opening": {"intro"},
    "intro": {"intro", "verse"},
    "prep": {"verse", "pre-chorus", "bridge"},
    "ceremony": {"verse", "pre-chorus", "bridge"},
    "celebration": {"chorus", "drop", "pre-chorus"},
    "emotional": {"bridge", "verse", "outro", "pre-chorus"},
    "dance": {"chorus", "drop"},
    "highlights": {"chorus", "bridge", "drop"},
    "ending": {"outro"},
}

# Loose story-arc progression for inconsistency checks
_PHASE_ORDER = [
    "opening",
    "intro",
    "prep",
    "ceremony",
    "emotional",
    "celebration",
    "dance",
    "highlights",
    "ending",
]
_PHASE_RANK = {p: i for i, p in enumerate(_PHASE_ORDER)}

# Issue codes that always expand regen to include previous neighbor
_ADJACENT_PAIR_CODES = frozenset(
    {
        "transition_adjacent_repeat",
        "transition_repetition",
        "motion_adjacent_repeat",
        "motion_repetition",
        "effect_adjacent_repeat",
        "effect_repetition",
        "emotional_bridge_weak",
        "weak_emotional_flow",
        "pacing_jump",
        "poor_pacing",
        "duplicate_source_window",
        "motion_intensity_jump",
        "speed_jolt",
        "grade_flip",
    }
)

_FORCE_REGEN_CODES = frozenset(
    {
        "duplicate_source_window",
        "motion_adjacent_repeat",
        "motion_repetition",
        "transition_adjacent_repeat",
        "transition_repetition",
        "effect_adjacent_repeat",
        "effect_repetition",
        "emotion_style_clash",
        "weak_emotional_flow",
        "beat_offset",
        "weak_music_sync",
        "story_inconsistency",
        "poor_pacing",
        "pacing_jump",
        "phase_stuck",
    }
)


def _clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(value)))


def _unique_ratio(values: Sequence[str]) -> float:
    if not values:
        return 1.0
    return len(set(values)) / len(values)


def _adjacent_repeat_rate(values: Sequence[str]) -> float:
    if len(values) < 2:
        return 0.0
    repeats = sum(1 for a, b in zip(values, values[1:]) if a == b)
    return repeats / (len(values) - 1)


def _max_run_length(values: Sequence[str]) -> Tuple[int, str]:
    if not values:
        return 0, ""
    best = 1
    best_val = values[0]
    cur = 1
    for a, b in zip(values, values[1:]):
        if a == b and a not in ("", "none"):
            cur += 1
            if cur > best:
                best = cur
                best_val = a
        else:
            cur = 1
    return best, best_val


def _window_overuse(values: Sequence[str], window: int = 4, threshold: int = 3) -> List[Tuple[int, str, int]]:
    """Return (index, token, count_in_window) when token appears >= threshold in last window."""
    hits: List[Tuple[int, str, int]] = []
    for i, val in enumerate(values):
        if not val or val == "none":
            continue
        start = max(0, i - window + 1)
        chunk = values[start : i + 1]
        count = sum(1 for v in chunk if v == val)
        if count >= threshold:
            hits.append((i, val, count))
    return hits


class EditorCritic:
    """Reviews a TimelinePlan and returns a CriticReport (no rendering)."""

    def __init__(
        self,
        *,
        regenerate_confidence_below: float = 0.35,
        regenerate_issue_severities: Sequence[str] = ("error",),
        max_regen_fraction: float = 0.45,
    ) -> None:
        self.regenerate_confidence_below = float(regenerate_confidence_below)
        self.regenerate_issue_severities = frozenset(regenerate_issue_severities)
        # Never flag more than this fraction of clips (keeps regen segment-scoped)
        self.max_regen_fraction = float(max_regen_fraction)

    def critique(
        self,
        plan: TimelinePlan,
        *,
        profile: Optional[StyleProfile | str] = None,
    ) -> CriticReport:
        """Evaluate ``plan`` and return quality score, issues, and segment regen targets."""
        style = self._resolve_profile(profile or plan.profile_id or plan.style_id)
        clips = list(plan.clips)
        issues: List[CriticIssue] = []
        suggestions: List[CriticSuggestion] = []

        if not clips:
            return CriticReport(
                quality_score=0.0,
                dimensions=[
                    DimensionScore(name=name, score=0.0, note="empty_plan")
                    for name in _WEIGHTS
                ],
                issues=[
                    CriticIssue(
                        code="empty_plan",
                        severity="error",
                        message="TimelinePlan has no clips to critique.",
                        dimension="story_pacing",
                    )
                ],
                suggestions=[
                    CriticSuggestion(
                        code="generate_plan",
                        message="Run the Decision Engine to produce clip decisions before critique.",
                        dimension="story_pacing",
                    )
                ],
                clips_requiring_regeneration=[],
                regen_segments=[],
                plan_id=plan.plan_id,
                clip_count=0,
            )

        dim_scores: Dict[str, DimensionScore] = {}
        dim_scores["story_pacing"] = self._eval_story_pacing(clips, style, issues, suggestions)
        dim_scores["music_synchronization"] = self._eval_music_sync(
            clips, plan, issues, suggestions
        )
        dim_scores["transition_diversity"] = self._eval_transition_diversity(
            clips, issues, suggestions
        )
        dim_scores["motion_diversity"] = self._eval_motion_diversity(clips, issues, suggestions)
        dim_scores["effect_density"] = self._eval_effect_density(
            clips, style, issues, suggestions
        )
        dim_scores["emotional_consistency"] = self._eval_emotional_consistency(
            clips, issues, suggestions
        )
        dim_scores["visual_continuity"] = self._eval_visual_continuity(
            clips, issues, suggestions
        )

        quality = sum(_WEIGHTS[k] * dim_scores[k].score for k in _WEIGHTS)
        quality = round(_clamp(quality), 4)

        regen, segments = self._clips_and_segments_to_regenerate(clips, issues)
        if regen:
            suggestions.append(
                CriticSuggestion(
                    code="regenerate_segments",
                    message=(
                        f"Regenerate {len(regen)} affected clip(s) across {len(segments)} "
                        "segment(s) only — do not rebuild the full timeline."
                    ),
                )
            )

        return CriticReport(
            quality_score=quality,
            dimensions=[dim_scores[k] for k in _WEIGHTS],
            issues=issues,
            suggestions=suggestions,
            clips_requiring_regeneration=regen,
            regen_segments=segments,
            plan_id=plan.plan_id,
            clip_count=len(clips),
            meta={
                "style_id": plan.style_id,
                "profile_id": plan.profile_id,
                "critic": "editor_critic_v2",
                "regen_mode": "segment_scoped",
                "detections": [
                    "transition_repetition",
                    "motion_repetition",
                    "effect_repetition",
                    "poor_pacing",
                    "weak_emotional_flow",
                    "weak_music_synchronization",
                    "story_inconsistencies",
                ],
            },
        )

    # ── Dimension evaluators ────────────────────────────────────

    def _eval_story_pacing(
        self,
        clips: Sequence[TimelineClipPlan],
        style: StyleProfile,
        issues: List[CriticIssue],
        suggestions: List[CriticSuggestion],
    ) -> DimensionScore:
        durations = [c.duration for c in clips]
        avg = sum(durations) / len(durations)
        avg_fit = _clamp(1.0 - abs(avg - style.preferred_dur) / max(style.preferred_dur, 0.5))

        jump_penalties = 0.0
        jump_count = 0
        for prev, cur in zip(clips, clips[1:]):
            a, b = prev.duration, cur.duration
            ratio = max(a, b) / max(min(a, b), 0.05)
            if ratio > 2.5:
                jump_count += 1
                jump_penalties += 0.08
                issues.append(
                    CriticIssue(
                        code="pacing_jump",
                        severity="warning",
                        message=f"Poor pacing: duration jump {ratio:.1f}x between clips.",
                        clip_id=cur.clip_id,
                        dimension="story_pacing",
                    )
                )
                issues.append(
                    CriticIssue(
                        code="poor_pacing",
                        severity="warning",
                        message=f"Poor pacing around clip (duration jump {ratio:.1f}x).",
                        clip_id=cur.clip_id,
                        dimension="story_pacing",
                    )
                )

        phase_mismatch = 0
        for clip in clips:
            if clip.story_section in _SOFT_PHASES and clip.duration < style.min_dur * 0.85:
                phase_mismatch += 1
                issues.append(
                    CriticIssue(
                        code="phase_too_short",
                        severity="info",
                        message=f"Soft phase '{clip.story_section}' clip is very short ({clip.duration:.2f}s).",
                        clip_id=clip.clip_id,
                        dimension="story_pacing",
                    )
                )
            if clip.story_section in _ENERGY_PHASES and clip.duration > style.max_dur * 1.05:
                phase_mismatch += 1
                issues.append(
                    CriticIssue(
                        code="phase_too_long",
                        severity="info",
                        message=f"Energy phase '{clip.story_section}' clip is long ({clip.duration:.2f}s).",
                        clip_id=clip.clip_id,
                        dimension="story_pacing",
                    )
                )

        # Duration plateau (many near-identical lengths) → poor pacing
        plateau = 0
        if len(durations) >= 4:
            for i in range(2, len(durations)):
                band = [durations[i - 2], durations[i - 1], durations[i]]
                if max(band) - min(band) < 0.2:
                    plateau += 1
                    issues.append(
                        CriticIssue(
                            code="poor_pacing",
                            severity="info",
                            message="Poor pacing: duration plateau (three near-identical lengths).",
                            clip_id=clips[i].clip_id,
                            dimension="story_pacing",
                        )
                    )

        # Story inconsistencies (phase order / stuck / missing ending)
        story_pen = self._detect_story_inconsistencies(clips, issues, suggestions)

        score = _clamp(
            0.45 * avg_fit
            + 0.30 * (1.0 - min(1.0, jump_penalties + 0.04 * plateau))
            + 0.15 * (1.0 - min(1.0, 0.05 * phase_mismatch))
            + 0.10 * (1.0 - min(1.0, story_pen))
        )
        if jump_count >= 2 or plateau >= 2:
            suggestions.append(
                CriticSuggestion(
                    code="smooth_pacing",
                    message="Improve pacing: reduce duration jumps and plateaus on affected segments only.",
                    dimension="story_pacing",
                )
            )
        if abs(avg - style.preferred_dur) > style.preferred_dur * 0.35:
            suggestions.append(
                CriticSuggestion(
                    code="retarget_duration",
                    message=f"Average clip length {avg:.2f}s is far from style preferred {style.preferred_dur:.2f}s.",
                    dimension="story_pacing",
                )
            )
        return DimensionScore(
            name="story_pacing",
            score=round(score, 4),
            note=f"avg_dur={avg:.2f} jumps={jump_count} plateau={plateau} story_pen={story_pen:.2f}",
        )

    def _detect_story_inconsistencies(
        self,
        clips: Sequence[TimelineClipPlan],
        issues: List[CriticIssue],
        suggestions: List[CriticSuggestion],
    ) -> float:
        """Return a 0–1 penalty mass for story-arc problems."""
        penalty = 0.0
        phases = [c.story_section for c in clips]

        # Stuck in one phase too long
        run, run_phase = _max_run_length(phases)
        if run >= max(4, len(clips) // 3) and run_phase:
            penalty += 0.25
            # Flag middle of the run (segment-scoped)
            for i, clip in enumerate(clips):
                if clip.story_section == run_phase:
                    # flag every other clip in a long run
                    if i > 0 and clips[i - 1].story_section == run_phase:
                        issues.append(
                            CriticIssue(
                                code="phase_stuck",
                                severity="warning",
                                message=f"Story inconsistency: stuck in '{run_phase}' for {run} clips.",
                                clip_id=clip.clip_id,
                                dimension="story_pacing",
                            )
                        )
                        issues.append(
                            CriticIssue(
                                code="story_inconsistency",
                                severity="warning",
                                message=f"Story arc stuck on '{run_phase}'.",
                                clip_id=clip.clip_id,
                                dimension="story_pacing",
                            )
                        )
                        break

        # Illegal regressions (e.g. ending → ceremony)
        for prev, cur in zip(clips, clips[1:]):
            pr = _PHASE_RANK.get(prev.story_section)
            cr = _PHASE_RANK.get(cur.story_section)
            if pr is None or cr is None:
                continue
            if pr >= _PHASE_RANK["ending"] - 0 and cr <= _PHASE_RANK.get("ceremony", 3):
                if prev.story_section == "ending" and cur.story_section not in ("ending", "highlights"):
                    penalty += 0.2
                    issues.append(
                        CriticIssue(
                            code="story_inconsistency",
                            severity="warning",
                            message=(
                                f"Story inconsistency: '{prev.story_section}' → '{cur.story_section}' "
                                "regresses the arc."
                            ),
                            clip_id=cur.clip_id,
                            dimension="story_pacing",
                        )
                    )
            # Large backward jumps (>3 ranks) mid-timeline
            if pr - cr >= 4 and prev.story_section != cur.story_section:
                penalty += 0.15
                issues.append(
                    CriticIssue(
                        code="story_inconsistency",
                        severity="info",
                        message=(
                            f"Story arc jumps backward '{prev.story_section}' → '{cur.story_section}'."
                        ),
                        clip_id=cur.clip_id,
                        dimension="story_pacing",
                    )
                )

        # Missing ending on longer plans
        if len(clips) >= 6 and phases[-1] not in ("ending", "outro") and "ending" not in phases[-3:]:
            penalty += 0.1
            issues.append(
                CriticIssue(
                    code="story_inconsistency",
                    severity="info",
                    message="Story inconsistency: plan lacks a clear ending phase near the close.",
                    clip_id=clips[-1].clip_id,
                    dimension="story_pacing",
                )
            )
            suggestions.append(
                CriticSuggestion(
                    code="restore_story_arc",
                    message="Repair story arc on affected segments (avoid regressions; close with ending).",
                    dimension="story_pacing",
                )
            )

        return _clamp(penalty)

    def _eval_music_sync(
        self,
        clips: Sequence[TimelineClipPlan],
        plan: TimelinePlan,
        issues: List[CriticIssue],
        suggestions: List[CriticSuggestion],
    ) -> DimensionScore:
        snap_hits = 0
        offset_pen = 0.0
        story_music_hits = 0
        weak_sync = 0
        for prev, clip in zip([None, *clips[:-1]], clips):  # type: ignore[list-item]
            ba = clip.beat_alignment
            if ba.snapped:
                snap_hits += 1
            offset_pen += min(0.15, abs(ba.offset_sec) * 0.5)
            if abs(ba.offset_sec) > 0.12:
                weak_sync += 1
                issues.append(
                    CriticIssue(
                        code="beat_offset",
                        severity="warning",
                        message=f"Weak music sync: beat alignment offset {ba.offset_sec:.3f}s.",
                        clip_id=clip.clip_id,
                        dimension="music_synchronization",
                    )
                )
                issues.append(
                    CriticIssue(
                        code="weak_music_sync",
                        severity="warning",
                        message=f"Weak music synchronization (offset {ba.offset_sec:.3f}s).",
                        clip_id=clip.clip_id,
                        dimension="music_synchronization",
                    )
                )

            preferred = _STORY_MUSIC.get(clip.story_section)
            if preferred and clip.music_section in preferred:
                story_music_hits += 1
            elif preferred:
                issues.append(
                    CriticIssue(
                        code="story_music_mismatch",
                        severity="info",
                        message=(
                            f"Story '{clip.story_section}' with music '{clip.music_section}' "
                            "may feel mismatched."
                        ),
                        clip_id=clip.clip_id,
                        dimension="music_synchronization",
                    )
                )

            if (
                clip.transition.name in _HARD_TRANSITIONS
                and ba.beat_strength < 0.85
                and clip.music_section not in ("chorus", "drop")
            ):
                weak_sync += 1
                issues.append(
                    CriticIssue(
                        code="hard_cut_weak_beat",
                        severity="info",
                        message="Hard transition on a relatively weak beat.",
                        clip_id=clip.clip_id,
                        dimension="music_synchronization",
                    )
                )

            # Music section change without snap / emphasis → weak sync
            if prev is not None and prev.music_section != clip.music_section:
                if not ba.snapped and clip.transition.name in _SOFT_TRANSITIONS:
                    weak_sync += 1
                    issues.append(
                        CriticIssue(
                            code="weak_music_sync",
                            severity="warning",
                            message=(
                                f"Weak music sync: section '{prev.music_section}'→"
                                f"'{clip.music_section}' without a clear cut/snap."
                            ),
                            clip_id=clip.clip_id,
                            dimension="music_synchronization",
                        )
                    )

        n = len(clips)
        snap_ratio = snap_hits / n
        music_fit = story_music_hits / n
        score = _clamp(
            0.40 * snap_ratio
            + 0.30 * music_fit
            + 0.20 * (1.0 - offset_pen / n)
            + 0.10 * (1.0 - min(1.0, weak_sync / max(1, n)))
        )
        if snap_ratio < 0.7 or weak_sync >= 2:
            suggestions.append(
                CriticSuggestion(
                    code="resnap_beats",
                    message="Tighten music sync on affected segments (snap boundaries / emphasize section changes).",
                    dimension="music_synchronization",
                )
            )
        if music_fit < 0.5:
            suggestions.append(
                CriticSuggestion(
                    code="align_story_music",
                    message="Align story sections with matching music sections on flagged clips.",
                    dimension="music_synchronization",
                )
            )
        return DimensionScore(
            name="music_synchronization",
            score=round(score, 4),
            note=f"snapped={snap_ratio:.2f} story_music={music_fit:.2f} weak={weak_sync}",
        )

    def _eval_transition_diversity(
        self,
        clips: Sequence[TimelineClipPlan],
        issues: List[CriticIssue],
        suggestions: List[CriticSuggestion],
    ) -> DimensionScore:
        names = [c.transition.name for c in clips]
        usable = [n for n in names if n != "none"] or names
        uniq = _unique_ratio(usable)
        adj = _adjacent_repeat_rate(names)
        run_len, run_val = _max_run_length(names)
        score = _clamp(0.55 * uniq + 0.25 * (1.0 - adj) + 0.20 * (1.0 - min(1.0, max(0, run_len - 1) / 4)))

        for prev, cur in zip(clips, clips[1:]):
            if prev.transition.name == cur.transition.name and cur.transition.name not in ("none",):
                issues.append(
                    CriticIssue(
                        code="transition_adjacent_repeat",
                        severity="warning",
                        message=f"Transition repetition: adjacent '{cur.transition.name}'.",
                        clip_id=cur.clip_id,
                        dimension="transition_diversity",
                    )
                )
                issues.append(
                    CriticIssue(
                        code="transition_repetition",
                        severity="warning",
                        message=f"Transition repetition detected ('{cur.transition.name}').",
                        clip_id=cur.clip_id,
                        dimension="transition_diversity",
                    )
                )

        for idx, token, count in _window_overuse(names, window=5, threshold=3):
            issues.append(
                CriticIssue(
                    code="transition_repetition",
                    severity="warning",
                    message=f"Transition repetition: '{token}' used {count}× in a short window.",
                    clip_id=clips[idx].clip_id,
                    dimension="transition_diversity",
                )
            )

        if run_len >= 3 and run_val not in ("", "none"):
            issues.append(
                CriticIssue(
                    code="transition_repetition",
                    severity="warning",
                    message=f"Transition repetition: run of {run_len}× '{run_val}'.",
                    clip_id=clips[min(len(clips) - 1, run_len)].clip_id
                    if len(clips) > run_len
                    else clips[-1].clip_id,
                    dimension="transition_diversity",
                )
            )

        if uniq < 0.35 and len(usable) >= 4:
            issues.append(
                CriticIssue(
                    code="transition_low_diversity",
                    severity="warning",
                    message=f"Only {len(set(usable))} distinct transitions across {len(usable)} clips.",
                    dimension="transition_diversity",
                )
            )
            suggestions.append(
                CriticSuggestion(
                    code="vary_transitions",
                    message="Regenerate only clips in repetitive transition segments.",
                    dimension="transition_diversity",
                )
            )
        return DimensionScore(
            name="transition_diversity",
            score=round(score, 4),
            note=f"unique={uniq:.2f} adjacent_repeat={adj:.2f} max_run={run_len}",
        )

    def _eval_motion_diversity(
        self,
        clips: Sequence[TimelineClipPlan],
        issues: List[CriticIssue],
        suggestions: List[CriticSuggestion],
    ) -> DimensionScore:
        names = [c.camera_motion.motion for c in clips]
        uniq = _unique_ratio(names)
        adj = _adjacent_repeat_rate(names)
        run_len, run_val = _max_run_length(names)
        score = _clamp(0.55 * uniq + 0.25 * (1.0 - adj) + 0.20 * (1.0 - min(1.0, max(0, run_len - 1) / 4)))

        for prev, cur in zip(clips, clips[1:]):
            if prev.camera_motion.motion == cur.camera_motion.motion:
                issues.append(
                    CriticIssue(
                        code="motion_adjacent_repeat",
                        severity="warning",
                        message=f"Motion repetition: adjacent '{cur.camera_motion.motion}'.",
                        clip_id=cur.clip_id,
                        dimension="motion_diversity",
                    )
                )
                issues.append(
                    CriticIssue(
                        code="motion_repetition",
                        severity="warning",
                        message=f"Motion repetition detected ('{cur.camera_motion.motion}').",
                        clip_id=cur.clip_id,
                        dimension="motion_diversity",
                    )
                )

        for idx, token, count in _window_overuse(names, window=5, threshold=3):
            issues.append(
                CriticIssue(
                    code="motion_repetition",
                    severity="warning",
                    message=f"Motion repetition: '{token}' used {count}× in a short window.",
                    clip_id=clips[idx].clip_id,
                    dimension="motion_diversity",
                )
            )

        if uniq < 0.35 and len(names) >= 4:
            issues.append(
                CriticIssue(
                    code="motion_low_diversity",
                    severity="warning",
                    message=f"Only {len(set(names))} distinct motions across {len(names)} clips.",
                    dimension="motion_diversity",
                )
            )
            suggestions.append(
                CriticSuggestion(
                    code="vary_motions",
                    message="Regenerate only clips in repetitive motion segments.",
                    dimension="motion_diversity",
                )
            )
        return DimensionScore(
            name="motion_diversity",
            score=round(score, 4),
            note=f"unique={uniq:.2f} adjacent_repeat={adj:.2f} max_run={run_len}",
        )

    def _eval_effect_density(
        self,
        clips: Sequence[TimelineClipPlan],
        style: StyleProfile,
        issues: List[CriticIssue],
        suggestions: List[CriticSuggestion],
    ) -> DimensionScore:
        densities = [len(c.effects) for c in clips]
        avg = sum(densities) / len(densities)
        if style.id in ("romantic", "luxury_wedding", "emotional", "documentary"):
            ideal = 0.25
        elif style.id in ("instagram_reel", "cinematic"):
            ideal = 0.55
        else:
            ideal = 0.4
        density_fit = _clamp(1.0 - abs(avg - ideal) / max(ideal, 0.25))

        overloaded = 0
        for clip in clips:
            if len(clip.effects) >= 2:
                overloaded += 1
                issues.append(
                    CriticIssue(
                        code="effect_stack_heavy",
                        severity="info",
                        message=f"Clip carries {len(clip.effects)} effects.",
                        clip_id=clip.clip_id,
                        dimension="effect_density",
                    )
                )
            for fx in clip.effects:
                cap = style.effect_caps.get(fx)
                if cap is not None and cap < 0.1 and fx in _AGGRESSIVE_FX:
                    issues.append(
                        CriticIssue(
                            code="effect_rare_overuse_risk",
                            severity="info",
                            message=f"Rare effect '{fx}' used under a low-cap style.",
                            clip_id=clip.clip_id,
                            dimension="effect_density",
                        )
                    )

        for prev, cur in zip(clips, clips[1:]):
            overlap = set(prev.effects) & set(cur.effects)
            if overlap:
                issues.append(
                    CriticIssue(
                        code="effect_adjacent_repeat",
                        severity="warning",
                        message=f"Effect repetition on adjacent clips: {sorted(overlap)}.",
                        clip_id=cur.clip_id,
                        dimension="effect_density",
                    )
                )
                issues.append(
                    CriticIssue(
                        code="effect_repetition",
                        severity="warning",
                        message=f"Effect repetition detected: {sorted(overlap)}.",
                        clip_id=cur.clip_id,
                        dimension="effect_density",
                    )
                )

        # Window overuse of individual effect tokens
        flat_tokens: List[str] = []
        token_owners: List[str] = []
        for clip in clips:
            for fx in clip.effects:
                flat_tokens.append(fx)
                token_owners.append(clip.clip_id)
        counts = Counter(flat_tokens)
        for fx, count in counts.items():
            if count >= max(3, len(clips) // 3):
                # Flag last occurrence clip
                for clip in reversed(clips):
                    if fx in clip.effects:
                        issues.append(
                            CriticIssue(
                                code="effect_repetition",
                                severity="warning",
                                message=f"Effect repetition: '{fx}' overused ({count}×).",
                                clip_id=clip.clip_id,
                                dimension="effect_density",
                            )
                        )
                        break

        score = _clamp(0.65 * density_fit + 0.35 * (1.0 - min(1.0, overloaded / max(1, len(clips)))))
        if avg > ideal + 0.35:
            suggestions.append(
                CriticSuggestion(
                    code="reduce_effects",
                    message=f"Effect density {avg:.2f} is high for style '{style.id}'; clean flagged segments.",
                    dimension="effect_density",
                )
            )
        return DimensionScore(
            name="effect_density",
            score=round(score, 4),
            note=f"avg_effects={avg:.2f} ideal≈{ideal:.2f}",
        )

    def _eval_emotional_consistency(
        self,
        clips: Sequence[TimelineClipPlan],
        issues: List[CriticIssue],
        suggestions: List[CriticSuggestion],
    ) -> DimensionScore:
        mismatches = 0
        flow_breaks = 0
        for clip in clips:
            soft_phase = clip.story_section in _SOFT_PHASES
            energy_phase = clip.story_section in _ENERGY_PHASES
            soft_look = (
                clip.transition.name in _SOFT_TRANSITIONS
                and clip.camera_motion.motion in _SOFT_MOTIONS
                and not any(fx in _AGGRESSIVE_FX for fx in clip.effects)
            )
            energy_look = (
                clip.transition.name in _HARD_TRANSITIONS
                or clip.camera_motion.motion in _ENERGY_MOTIONS
                or any(fx in _AGGRESSIVE_FX for fx in clip.effects)
            )

            if soft_phase and energy_look and not soft_look:
                mismatches += 1
                issues.append(
                    CriticIssue(
                        code="emotion_style_clash",
                        severity="warning",
                        message=(
                            f"Weak emotional flow: soft phase '{clip.story_section}' "
                            "uses energetic edit grammar."
                        ),
                        clip_id=clip.clip_id,
                        dimension="emotional_consistency",
                    )
                )
                issues.append(
                    CriticIssue(
                        code="weak_emotional_flow",
                        severity="warning",
                        message=f"Weak emotional flow on '{clip.story_section}'.",
                        clip_id=clip.clip_id,
                        dimension="emotional_consistency",
                    )
                )
            if energy_phase and soft_look and clip.speed < 0.95:
                mismatches += 1
                issues.append(
                    CriticIssue(
                        code="energy_phase_too_soft",
                        severity="info",
                        message=f"Energy phase '{clip.story_section}' looks overly soft/slow.",
                        clip_id=clip.clip_id,
                        dimension="emotional_consistency",
                    )
                )

        # Abrupt tone flips + oscillation (soft-energy-soft)
        for i in range(len(clips) - 1):
            prev, cur = clips[i], clips[i + 1]
            prev_soft = prev.story_section in _SOFT_PHASES
            cur_energy = cur.story_section in _ENERGY_PHASES
            if prev_soft and cur_energy and cur.transition.name in _SOFT_TRANSITIONS:
                flow_breaks += 1
                issues.append(
                    CriticIssue(
                        code="emotional_bridge_weak",
                        severity="info",
                        message="Soft→energy story shift may need a clearer cut.",
                        clip_id=cur.clip_id,
                        dimension="emotional_consistency",
                    )
                )
                issues.append(
                    CriticIssue(
                        code="weak_emotional_flow",
                        severity="warning",
                        message="Weak emotional flow across soft→energy boundary.",
                        clip_id=cur.clip_id,
                        dimension="emotional_consistency",
                    )
                )

        for i in range(len(clips) - 2):
            a, b, c = clips[i], clips[i + 1], clips[i + 2]
            a_soft = a.story_section in _SOFT_PHASES or (
                a.camera_motion.motion in _SOFT_MOTIONS and a.transition.name in _SOFT_TRANSITIONS
            )
            b_energy = b.story_section in _ENERGY_PHASES or b.camera_motion.motion in _ENERGY_MOTIONS
            c_soft = c.story_section in _SOFT_PHASES or (
                c.camera_motion.motion in _SOFT_MOTIONS and c.transition.name in _SOFT_TRANSITIONS
            )
            if a_soft and b_energy and c_soft:
                flow_breaks += 1
                issues.append(
                    CriticIssue(
                        code="weak_emotional_flow",
                        severity="warning",
                        message="Weak emotional flow: soft→energy→soft oscillation.",
                        clip_id=b.clip_id,
                        dimension="emotional_consistency",
                    )
                )

        score = _clamp(1.0 - 0.12 * mismatches - 0.06 * flow_breaks)
        if mismatches >= 2 or flow_breaks >= 2:
            suggestions.append(
                CriticSuggestion(
                    code="match_grammar_to_phase",
                    message="Repair emotional flow only on affected segments (match grammar to phase).",
                    dimension="emotional_consistency",
                )
            )
        return DimensionScore(
            name="emotional_consistency",
            score=round(score, 4),
            note=f"mismatches={mismatches} flow_breaks={flow_breaks}",
        )

    def _eval_visual_continuity(
        self,
        clips: Sequence[TimelineClipPlan],
        issues: List[CriticIssue],
        suggestions: List[CriticSuggestion],
    ) -> DimensionScore:
        problems = 0
        for prev, cur in zip(clips, clips[1:]):
            inten_delta = abs(prev.camera_motion.intensity - cur.camera_motion.intensity)
            if inten_delta > 0.45:
                problems += 1
                issues.append(
                    CriticIssue(
                        code="motion_intensity_jump",
                        severity="info",
                        message=f"Camera intensity jumps by {inten_delta:.2f}.",
                        clip_id=cur.clip_id,
                        dimension="visual_continuity",
                    )
                )
            if (
                prev.color_grade.look != cur.color_grade.look
                and prev.color_grade.look not in ("none",)
                and cur.color_grade.look not in ("none",)
            ):
                problems += 1
                issues.append(
                    CriticIssue(
                        code="grade_flip",
                        severity="warning",
                        message=(
                            f"Color grade flips {prev.color_grade.look} → {cur.color_grade.look}."
                        ),
                        clip_id=cur.clip_id,
                        dimension="visual_continuity",
                    )
                )
            if abs(prev.speed - cur.speed) > 0.2:
                problems += 1
                issues.append(
                    CriticIssue(
                        code="speed_jolt",
                        severity="warning",
                        message=f"Playback speed jolts {prev.speed:.2f} → {cur.speed:.2f}.",
                        clip_id=cur.clip_id,
                        dimension="visual_continuity",
                    )
                )
            if (
                prev.video_id == cur.video_id
                and abs(prev.source_start - cur.source_start) < 0.05
                and abs(prev.source_end - cur.source_end) < 0.05
            ):
                problems += 1
                issues.append(
                    CriticIssue(
                        code="duplicate_source_window",
                        severity="error",
                        message="Adjacent clips reuse the same source window.",
                        clip_id=cur.clip_id,
                        dimension="visual_continuity",
                    )
                )

        score = _clamp(1.0 - 0.1 * problems)
        if problems >= 3:
            suggestions.append(
                CriticSuggestion(
                    code="smooth_continuity",
                    message="Reduce intensity/grade/speed jolts on affected adjacent segments only.",
                    dimension="visual_continuity",
                )
            )
        return DimensionScore(
            name="visual_continuity",
            score=round(score, 4),
            note=f"continuity_flags={problems}",
        )

    # ── Segment-scoped regeneration set ─────────────────────────

    def _clips_and_segments_to_regenerate(
        self,
        clips: Sequence[TimelineClipPlan],
        issues: List[CriticIssue],
    ) -> Tuple[List[str], List[RegenSegment]]:
        """
        Flag only affected clips and group them into contiguous segments.

        Never implies regenerating the entire timeline.
        """
        id_to_index = {c.clip_id: i for i, c in enumerate(clips)}
        flagged: Set[str] = set()
        reasons: Dict[str, Set[str]] = {c.clip_id: set() for c in clips}

        for clip in clips:
            if clip.confidence_score < self.regenerate_confidence_below:
                flagged.add(clip.clip_id)
                reasons[clip.clip_id].add("low_confidence")

        for issue in issues:
            if not issue.clip_id or issue.clip_id not in id_to_index:
                continue
            force = issue.code in _FORCE_REGEN_CODES and issue.severity in ("warning", "error")
            if issue.severity in self.regenerate_issue_severities or force:
                flagged.add(issue.clip_id)
                reasons[issue.clip_id].add(issue.code)
                # Expand to previous neighbor for adjacent-pair problems
                if issue.code in _ADJACENT_PAIR_CODES:
                    idx = id_to_index[issue.clip_id]
                    if idx > 0:
                        prev_id = clips[idx - 1].clip_id
                        flagged.add(prev_id)
                        reasons[prev_id].add(issue.code)

        # Cap flagged set so we never regenerate the whole timeline
        max_n = max(1, int(len(clips) * self.max_regen_fraction))
        if len(flagged) > max_n:
            # Prefer higher-severity / more reasons
            ranked = sorted(
                flagged,
                key=lambda cid: (
                    -len(reasons.get(cid, ())),
                    id_to_index.get(cid, 0),
                ),
            )
            flagged = set(ranked[:max_n])

        ordered_ids = [c.clip_id for c in clips if c.clip_id in flagged]
        segments = self._group_regen_segments(clips, flagged, reasons)
        return ordered_ids, segments

    def _group_regen_segments(
        self,
        clips: Sequence[TimelineClipPlan],
        flagged: Set[str],
        reasons: Dict[str, Set[str]],
    ) -> List[RegenSegment]:
        if not flagged:
            return []
        segments: List[RegenSegment] = []
        start: Optional[int] = None
        for i, clip in enumerate(clips):
            if clip.clip_id in flagged:
                if start is None:
                    start = i
            elif start is not None:
                segments.append(self._make_segment(clips, start, i - 1, reasons))
                start = None
        if start is not None:
            segments.append(self._make_segment(clips, start, len(clips) - 1, reasons))
        return segments

    def _make_segment(
        self,
        clips: Sequence[TimelineClipPlan],
        start: int,
        end: int,
        reasons: Dict[str, Set[str]],
    ) -> RegenSegment:
        ids = [clips[i].clip_id for i in range(start, end + 1)]
        reason_set: Set[str] = set()
        for cid in ids:
            reason_set |= reasons.get(cid, set())
        return RegenSegment(
            start_index=start,
            end_index=end,
            clip_ids=ids,
            reasons=sorted(reason_set),
        )

    # Back-compat alias used by older callers/tests
    def _clips_to_regenerate(
        self,
        clips: Sequence[TimelineClipPlan],
        issues: List[CriticIssue],
    ) -> List[str]:
        regen, _segments = self._clips_and_segments_to_regenerate(clips, issues)
        return regen

    def _resolve_profile(self, profile: StyleProfile | str) -> StyleProfile:
        if isinstance(profile, StyleProfile):
            return profile
        return get_profile(str(profile))
