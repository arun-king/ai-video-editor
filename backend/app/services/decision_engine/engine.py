"""Main Decision Engine — Analysis → Planning → Decision."""

from __future__ import annotations

import copy
import random
from typing import Any, Dict, List, Optional, Sequence

from app.services.decision_engine.analysis import analyses_from_scenes, scene_to_analysis
from app.services.decision_engine.history import DecisionRecord, EditHistory, duration_band
from app.services.decision_engine.models import (
    ClipAnalysis,
    ClipEditDecision,
    EditingPlan,
    MusicFeatures,
)
from app.services.decision_engine.profiles import get_profile
from app.services.decision_engine.selectors import (
    decide_duration,
    decide_effects,
    decide_grade,
    decide_motion,
    decide_transition,
)
from app.services.decision_engine.story import (
    assign_phase_for_time,
    build_story_plan,
    score_clip_for_phase,
)
from app.services.timeline.models import Beat, Scene


def plan_edit(
    *,
    style_id: str,
    scenes: Sequence[Scene],
    beats: Sequence[Beat] | None = None,
    music_duration: float,
    music_start: float = 0.0,
    bpm: float = 100.0,
    analyses: Sequence[ClipAnalysis] | None = None,
    seed: Optional[int] = None,
    apply_grade: bool = False,
) -> EditingPlan:
    """
    Produce a full EditingPlan from scenes + music context.

    Rendering should execute this plan; it must not invent creative intent.
    """
    profile = get_profile(style_id)
    rng = random.Random(seed)
    beats = list(beats or [])
    music_duration = max(1.0, float(music_duration))

    if analyses is None:
        analyses = analyses_from_scenes(
            scenes,
            beats=beats,
            music_duration=music_duration,
            bpm=bpm,
        )
    analyses = list(analyses)
    if not analyses and scenes:
        analyses = [
            scene_to_analysis(s, beats=beats, music_duration=music_duration, bpm=bpm)
            for s in scenes
        ]

    story = build_story_plan(profile, music_duration, analyses)
    grade = decide_grade(profile)
    if not apply_grade:
        grade.look = "none"
        grade.strength = 0.0
        grade.scope = "none"
        grade.reasons = ["grade_deferred_motion_only"]

    history = EditHistory(window=8)
    used: Dict[str, int] = {}
    decisions: List[ClipEditDecision] = []
    trace: List[Dict[str, Any]] = []

    t = 0.0
    clip_index = 0
    beat_times = sorted(
        {round(float(b.timestamp), 3) for b in beats if b.timestamp >= music_start}
    )
    if not beat_times:
        step = max(0.5, profile.preferred_dur * 0.5)
        cur = music_start
        while cur < music_start + music_duration:
            beat_times.append(round(cur, 3))
            cur += step

    while t < music_duration - 0.05 and clip_index < 200:
        phase = assign_phase_for_time(story, t, music_duration)
        picked = _pick_clip(analyses, phase, used, rng)
        if picked is None:
            break

        analysis = copy.deepcopy(picked)
        analysis.music = _music_at(beats, music_start + t, music_duration, bpm)

        remaining = music_duration - t
        dur, dur_reasons = decide_duration(
            analysis, profile, history, phase=phase, remaining=remaining, rng=rng
        )
        timeline_start = t
        timeline_end = t + dur
        if profile.sync_mode in ("strict", "balanced") and beat_times:
            target = music_start + timeline_end
            nxt = _next_beat(beat_times, target)
            if nxt is not None:
                snapped = nxt - music_start
                if snapped > timeline_start + profile.min_dur * 0.85:
                    if snapped - timeline_start <= profile.max_dur * 1.15:
                        timeline_end = snapped
                        dur = timeline_end - timeline_start

        src_len = max(0.05, analysis.source_end - analysis.source_start)
        use = min(dur, src_len)
        src_start = analysis.source_start
        src_end = src_start + use
        if use < dur and profile.sync_mode != "strict":
            timeline_end = timeline_start + use
            dur = use

        is_first = clip_index == 0
        transition = decide_transition(
            analysis, profile, history, is_first=is_first, rng=rng
        )
        motion = decide_motion(analysis, profile, history, phase=phase, rng=rng)
        effects = decide_effects(analysis, profile, history, phase=phase, rng=rng)

        playback = 1.0
        slow_cap = profile.effect_caps.get("slow_mo", 0.0)
        if (
            slow_cap > 0
            and analysis.scores.emotion >= 0.75
            and phase in ("emotional", "ceremony", "ending")
            and rng.random() < slow_cap
            and history.effect_fraction("slow_mo") < slow_cap
        ):
            playback = 0.85
            if "slow_mo" not in effects.effects:
                effects.effects = list(effects.effects) + ["slow_mo"]
            effects.reasons.append("emotional_slow_mo")

        decision = ClipEditDecision(
            clip_id=f"{analysis.clip_id}#{clip_index}",
            video_id=analysis.video_id,
            source_start=round(src_start, 3),
            source_end=round(src_end, 3),
            timeline_start=round(timeline_start, 3),
            timeline_end=round(timeline_end, 3),
            story_phase=phase,
            transition=transition,
            motion=motion,
            effects=effects,
            playback_speed=playback,
            reasons=dur_reasons + [f"picked_for:{phase}"],
        )
        decisions.append(decision)

        history.push(
            DecisionRecord(
                transition_name=transition.name,
                transition_category=transition.category,
                motion=motion.motion,
                effects=list(effects.effects),
                duration_band=duration_band(dur),
                playback_speed=playback,
            )
        )
        used[picked.clip_id] = used.get(picked.clip_id, 0) + 1

        for p in story.phases:
            if p.id == phase and decision.clip_id not in p.clip_ids:
                p.clip_ids.append(decision.clip_id)

        trace.append(
            {
                "index": clip_index,
                "clip_id": decision.clip_id,
                "source_clip_id": picked.clip_id,
                "phase": phase,
                "transition": transition.name,
                "motion": motion.motion,
                "effects": list(effects.effects),
                "duration": round(dur, 3),
                "reasons": {
                    "duration": dur_reasons,
                    "transition": transition.reasons,
                    "motion": motion.reasons,
                    "effects": effects.reasons,
                },
            }
        )

        t = timeline_end
        clip_index += 1
        if music_duration - t < profile.min_dur * 0.6:
            break

    return EditingPlan(
        style_id=style_id,
        profile_id=profile.id,
        music_start=music_start,
        story=story,
        grade=grade,
        clips=decisions,
        decision_trace=trace,
        meta={
            "seed": seed,
            "bpm": bpm,
            "music_duration": music_duration,
            "clip_count": len(decisions),
            "apply_grade": apply_grade,
            "engine": "decision_engine_v1",
        },
    )


def _music_at(
    beats: Sequence[Beat],
    music_time: float,
    music_duration: float,
    bpm: float,
) -> MusicFeatures:
    stub = Scene(
        id="_",
        start=0.0,
        end=1.0,
        duration=1.0,
    )
    return scene_to_analysis(
        stub,
        beats=beats,
        music_duration=music_duration,
        music_time=music_time,
        bpm=bpm,
    ).music


def _pick_clip(
    analyses: Sequence[ClipAnalysis],
    phase: str,
    used: Dict[str, int],
    rng: random.Random,
) -> Optional[ClipAnalysis]:
    if not analyses:
        return None
    scored = []
    for a in analyses:
        penalty = 1.0 / (1.0 + used.get(a.clip_id, 0) * 1.8)
        if used.get(a.clip_id, 0) > 0 and len(analyses) > 1:
            penalty *= 0.55
        if used.get(a.clip_id, 0) >= 3:
            penalty *= 0.25
        s = score_clip_for_phase(a, phase) * penalty
        scored.append((s, a))
    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[: min(5, len(scored))]
    weights = [max(0.05, s) for s, _ in top]
    total = sum(weights)
    r = rng.random() * total
    acc = 0.0
    for w, (_s, a) in zip(weights, top):
        acc += w
        if r <= acc:
            return a
    return top[0][1]


def _next_beat(beat_times: Sequence[float], target: float) -> Optional[float]:
    for bt in beat_times:
        if bt >= target - 0.02:
            return float(bt)
    return None
