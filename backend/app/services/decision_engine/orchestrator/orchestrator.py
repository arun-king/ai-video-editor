"""
Decision Orchestrator — control plane of the Decision Engine.

Execution order
---------------
Analysis (inputs) → Story Planning → Candidate Generation → Candidate Scoring
→ Anti-Repetition → Timeline Builder → Editor Critic → TimelinePlan

The Orchestrator never builds FFmpeg graphs. The renderer must consume
only the resulting ``TimelinePlan``.
"""

from __future__ import annotations

import copy
import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from app.services.decision_engine.analysis import analyses_from_scenes, scene_to_analysis
from app.services.decision_engine.anti_repetition import AntiRepetitionEngine
from app.services.decision_engine.candidates import CandidateGenerator, CandidateScorer
from app.services.decision_engine.critic import CriticReport, EditorCritic
from app.services.decision_engine.history_manager import HistoryManager
from app.services.decision_engine.models import ClipAnalysis
from app.services.decision_engine.profiles import StyleProfile, get_profile
from app.services.decision_engine.story import (
    assign_phase_for_time,
    build_story_plan,
    score_clip_for_phase,
)
from app.services.decision_engine.timeline_plan.builder import TimelineBuilder
from app.services.decision_engine.timeline_plan.models import ColorGradeSpec, TimelinePlan
from app.services.decision_engine.trace import DecisionTrace
from app.services.timeline.models import Beat, Scene


@dataclass
class OrchestratorResult:
    """Output of a full Decision Engine planning run."""

    timeline_plan: TimelinePlan
    critic_report: CriticReport
    decision_trace: List[Dict[str, Any]] = field(default_factory=list)
    story: Any = None
    meta: Dict[str, Any] = field(default_factory=dict)


class DecisionOrchestrator:
    """Coordinates Decision Engine modules into a TimelinePlan + critic report."""

    def __init__(
        self,
        *,
        generator: Optional[CandidateGenerator] = None,
        scorer: Optional[CandidateScorer] = None,
        anti_repetition: Optional[AntiRepetitionEngine] = None,
        builder: Optional[TimelineBuilder] = None,
        critic: Optional[EditorCritic] = None,
    ) -> None:
        self.generator = generator or CandidateGenerator()
        self.scorer = scorer or CandidateScorer()
        self.anti_repetition = anti_repetition or AntiRepetitionEngine()
        self.builder = builder or TimelineBuilder()
        self.critic = critic or EditorCritic()

    def plan(
        self,
        *,
        style_id: str,
        analyses: Sequence[ClipAnalysis] = (),
        music_analysis: Optional[Any] = None,
        music_duration: float = 0.0,
        music_start: float = 0.0,
        seed: Optional[int] = None,
        constraints: Optional[dict] = None,
        scenes: Sequence[Scene] | None = None,
        beats: Sequence[Beat] | None = None,
        bpm: float = 100.0,
        project_id: Optional[str] = None,
    ) -> OrchestratorResult:
        """Run Analysis adapters → … → Editor Critic → TimelinePlan."""
        constraints = dict(constraints or {})
        profile = get_profile(style_id)
        rng = random.Random(seed)
        beats_list = list(beats or [])
        if music_analysis and not beats_list:
            beats_list = list(getattr(music_analysis, "beats", None) or [])

        music_duration = max(1.0, float(music_duration or 0.0))
        music_start = float(music_start or 0.0)
        apply_grade = bool(constraints.get("apply_grade", False))
        max_clips = int(constraints.get("max_clips", 200))
        critic_regen = bool(constraints.get("critic_regen", True))

        analysis_list = list(analyses)
        if not analysis_list and scenes:
            analysis_list = analyses_from_scenes(
                scenes,
                beats=beats_list,
                music_duration=music_duration,
                bpm=bpm,
            )
        if not analysis_list:
            raise ValueError("DecisionOrchestrator.plan requires analyses or scenes")

        # ── Story Planning ──────────────────────────────────────
        story = build_story_plan(profile, music_duration, analysis_list)

        beat_times = sorted(
            {round(float(b.timestamp), 3) for b in beats_list if b.timestamp >= music_start}
        )
        if not beat_times:
            step = max(0.5, profile.preferred_dur * 0.5)
            cur = music_start
            while cur < music_start + music_duration:
                beat_times.append(round(cur, 3))
                cur += step

        history = HistoryManager(token_window=20, time_window_sec=10.0)
        used: Dict[str, int] = {}
        slots: List[dict] = []
        decision_trace = DecisionTrace()

        t = 0.0
        clip_index = 0
        previous_analysis: Optional[ClipAnalysis] = None

        while t < music_duration - 0.05 and clip_index < max_clips:
            phase = assign_phase_for_time(story, t, music_duration)
            picked = self._pick_analysis(analysis_list, phase, used, rng)
            if picked is None:
                break

            analysis = copy.deepcopy(picked)
            analysis.music = scene_to_analysis(
                Scene(
                    id="_",
                    start=0.0,
                    end=1.0,
                    duration=1.0,
                ),
                beats=beats_list,
                music_duration=music_duration,
                music_time=music_start + t,
                bpm=bpm,
            ).music
            analysis.source_start = picked.source_start
            analysis.source_end = picked.source_end
            analysis.clip_id = picked.clip_id
            analysis.video_id = picked.video_id

            remaining = music_duration - t
            slot = self._decide_slot(
                analysis=analysis,
                profile=profile,
                history=history,
                phase=phase,
                remaining=remaining,
                timeline_t=t,
                music_start=music_start,
                beat_times=beat_times,
                is_first=(clip_index == 0),
                previous_analysis=previous_analysis,
                apply_grade=apply_grade,
                rng=rng,
                clip_index=clip_index,
                decision_trace=decision_trace,
            )
            if slot is None:
                break

            slots.append(slot)
            history.record(
                transition=slot["candidate"].transition.name,
                motion=slot["candidate"].motion.motion,
                effects=list(slot["candidate"].effect_stack or []),
                color_grade=slot["candidate"].color_grade.look,
                duration=float(slot["timeline_end"] - slot["timeline_start"]),
                speed=float(slot["candidate"].speed or 1.0),
                timeline_start=float(slot["timeline_start"]),
                clip_id=str(slot["clip_id"]),
                story_section=phase,
                music_section=str(slot["music_section"]),
            )
            used[picked.clip_id] = used.get(picked.clip_id, 0) + 1
            previous_analysis = picked

            t = float(slot["timeline_end"])
            clip_index += 1
            if music_duration - t < profile.min_dur * 0.6:
                break

        grade = (
            ColorGradeSpec(
                look=profile.grade_look,
                strength=float(profile.grade_strength),
                scope="timeline" if not profile.allow_per_clip_grade else "clip",
            )
            if apply_grade and profile.grade_strength > 0.05
            else ColorGradeSpec(look="none", strength=0.0, scope="none")
        )

        # ── Timeline Builder ────────────────────────────────────
        timeline_plan = self.builder.build_from_slots(
            style_id=style_id,
            profile_id=profile.id,
            music_start=music_start,
            slots=slots,
            color_grade=grade,
            project_id=project_id,
            meta={
                "seed": seed,
                "bpm": bpm,
                "music_duration": music_duration,
                "engine": "decision_engine_orchestrator_v1",
                "apply_grade": apply_grade,
            },
        )

        # ── Editor Critic (segment-scoped regen only) ───────────
        critic_report = self.critic.critique(timeline_plan, profile=profile)

        if (
            critic_regen
            and critic_report.clips_requiring_regeneration
            and critic_report.quality_score < 0.7
        ):
            # Never regenerate the entire timeline — only affected segments
            flagged = list(critic_report.clips_requiring_regeneration)
            if len(flagged) >= max(1, int(0.9 * max(1, len(slots)))):
                # Safety: shrink to segment clips from report when nearly-all flagged
                segment_ids: List[str] = []
                for seg in critic_report.regen_segments or []:
                    segment_ids.extend(list(seg.clip_ids or []))
                if segment_ids:
                    flagged = list(dict.fromkeys(segment_ids))
                else:
                    flagged = flagged[: max(1, len(slots) // 3)]

            timeline_plan, critic_report, regen_trace = self._regenerate_flagged(
                timeline_plan=timeline_plan,
                slots=slots,
                flagged_ids=flagged,
                profile=profile,
                history=history,
                apply_grade=apply_grade,
                rng=rng,
                decision_trace=decision_trace,
            )
            timeline_plan.meta = {
                **dict(timeline_plan.meta or {}),
                "critic_regen": True,
                "regen_mode": "segment_scoped",
                "regen_clip_count": len(flagged),
                "regen_segment_count": len(critic_report.regen_segments or []),
            }
            # regen entries already appended onto decision_trace

        return OrchestratorResult(
            timeline_plan=timeline_plan,
            critic_report=critic_report,
            decision_trace=decision_trace.to_list(),
            story=story,
            meta={
                "seed": seed,
                "profile_id": profile.id,
                "clip_count": timeline_plan.clip_count,
                "quality_score": critic_report.quality_score,
                "engine": "decision_engine_orchestrator_v1",
                "decision_trace_schema": "decision_trace.v2",
                "story_chronology_mode": getattr(story, "chronology_mode", "style"),
                "story_chronology_confidence": getattr(story, "chronology_confidence", 0.0),
                "story_footage_phase_order": list(getattr(story, "footage_phase_order", None) or []),
            },
        )

    def plan_from_scenes(
        self,
        *,
        style_id: str,
        scenes: Sequence[Scene],
        beats: Sequence[Beat] | None = None,
        music_duration: float,
        music_start: float = 0.0,
        bpm: float = 100.0,
        seed: Optional[int] = None,
        apply_grade: bool = False,
        project_id: Optional[str] = None,
    ) -> OrchestratorResult:
        """Convenience entry used by event-step / project pipelines."""
        return self.plan(
            style_id=style_id,
            scenes=scenes,
            beats=beats,
            music_duration=music_duration,
            music_start=music_start,
            bpm=bpm,
            seed=seed,
            project_id=project_id,
            constraints={"apply_grade": apply_grade},
        )

    # ── Internals ───────────────────────────────────────────────

    def _decide_slot(
        self,
        *,
        analysis: ClipAnalysis,
        profile: StyleProfile,
        history: HistoryManager,
        phase: str,
        remaining: float,
        timeline_t: float,
        music_start: float,
        beat_times: Sequence[float],
        is_first: bool,
        previous_analysis: Optional[ClipAnalysis],
        apply_grade: bool,
        rng: random.Random,
        clip_index: int,
        decision_trace: Optional[DecisionTrace] = None,
        regenerated: bool = False,
    ) -> Optional[dict]:
        # Candidate Generation
        candidates = self.generator.generate(
            analysis,
            profile,
            count=12,
            is_first=is_first,
            remaining=remaining,
        )
        if not apply_grade:
            for cand in candidates:
                cand.color_grade = ColorGradeSpec(look="none", strength=0.0, scope="none")

        # Candidate Scoring
        scored = self.scorer.score_candidates(
            candidates,
            analysis=analysis,
            profile=profile,
            history=history,  # enables diversity / continuity-aware scoring
            phase=phase,
            previous_analysis=previous_analysis,
        )

        # Anti-Repetition (score reweight only)
        adjusted = self.anti_repetition.reweight(scored, history, profile=profile)
        if not adjusted:
            return None

        # Soft top-k sample with temperature so regenerates diverge
        top = adjusted[: min(5, len(adjusted))]
        temperature = 1.35
        weights = [max(0.05, row.adjusted_score) ** (1.0 / temperature) for row in top]
        total = sum(weights) or 1.0
        pick_r = rng.random() * total
        acc = 0.0
        chosen = top[0]
        for weight, row in zip(weights, top):
            acc += weight
            if pick_r <= acc:
                chosen = row
                break

        duration = float(chosen.candidate.duration)
        duration = max(profile.min_dur, min(profile.max_dur, duration, remaining, analysis.duration))
        timeline_start = timeline_t
        timeline_end = timeline_start + duration
        snapped = False
        beat_offset = 0.0
        if profile.sync_mode in ("strict", "balanced") and beat_times:
            target = music_start + timeline_end
            nxt = next((bt for bt in beat_times if bt >= target - 0.02), None)
            if nxt is not None:
                snapped_end = nxt - music_start
                if snapped_end > timeline_start + profile.min_dur * 0.85:
                    if snapped_end - timeline_start <= profile.max_dur * 1.15:
                        beat_offset = snapped_end - timeline_end
                        timeline_end = snapped_end
                        duration = timeline_end - timeline_start
                        snapped = True

        # Keep candidate duration aligned with placed slot
        placed = chosen.candidate.model_copy(deep=True)
        placed.duration = round(duration, 3)

        beat_start = music_start + timeline_start
        beat_end = music_start + timeline_end
        strength = float(analysis.music.beat_strength or 1.0)
        clip_id = f"{analysis.clip_id}#{clip_index}"

        if decision_trace is not None:
            runners = [row for row in top if row is not chosen][:3]
            decision_trace.record_slot(
                index=clip_index,
                clip_id=clip_id,
                source_clip_id=str(analysis.clip_id),
                phase=phase,
                analysis=analysis,
                profile=profile,
                candidate=placed,
                adjusted=chosen,
                music_section=str(analysis.music.section),
                duration=float(placed.duration),
                snapped=snapped,
                beat_offset=beat_offset,
                regenerated=regenerated,
                runners_up=runners,
            )

        return {
            "analysis": analysis,
            "candidate": placed,
            "phase": phase,
            "music_section": analysis.music.section,
            "timeline_start": round(timeline_start, 3),
            "timeline_end": round(timeline_end, 3),
            "beat_start": round(beat_start, 3),
            "beat_end": round(beat_end, 3),
            "beat_strength": strength,
            "snapped": snapped,
            "beat_offset": round(beat_offset, 4),
            "adjusted_score": chosen.adjusted_score,
            "clip_id": clip_id,
        }

    def _pick_analysis(
        self,
        analyses: Sequence[ClipAnalysis],
        phase: str,
        used: Dict[str, int],
        rng: random.Random,
    ) -> Optional[ClipAnalysis]:
        if not analyses:
            return None
        scored = []
        for analysis in analyses:
            penalty = 1.0 / (1.0 + used.get(analysis.clip_id, 0) * 1.8)
            if used.get(analysis.clip_id, 0) > 0 and len(analyses) > 1:
                penalty *= 0.55
            if used.get(analysis.clip_id, 0) >= 3:
                penalty *= 0.25
            scored.append((score_clip_for_phase(analysis, phase) * penalty, analysis))
        scored.sort(key=lambda row: row[0], reverse=True)
        top = scored[: min(5, len(scored))]
        weights = [max(0.05, s) for s, _ in top]
        total = sum(weights) or 1.0
        pick_r = rng.random() * total
        acc = 0.0
        for weight, (_s, analysis) in zip(weights, top):
            acc += weight
            if pick_r <= acc:
                return analysis
        return top[0][1]

    def _regenerate_flagged(
        self,
        *,
        timeline_plan: TimelinePlan,
        slots: List[dict],
        flagged_ids: Sequence[str],
        profile: StyleProfile,
        history: HistoryManager,
        apply_grade: bool,
        rng: random.Random,
        decision_trace: Optional[DecisionTrace] = None,
    ) -> tuple[TimelinePlan, CriticReport, List[Dict[str, Any]]]:
        """
        Re-decide ONLY flagged slots (affected segments).

        Non-flagged slots keep their creative decisions and timeline windows.
        Does not rebuild story planning or re-run the full candidate search
        for the entire timeline.
        """
        flagged = set(flagged_ids)
        # Hard guard: refuse full-timeline regeneration
        if slots and len(flagged) >= len(slots):
            keep = max(1, len(slots) // 3)
            # Prefer earliest flagged ids in timeline order
            ordered = [s["clip_id"] for s in slots if s["clip_id"] in flagged][:keep]
            flagged = set(ordered)

        regen_trace: List[Dict[str, Any]] = []
        new_slots: List[dict] = []
        # Rebuild history chronologically while regenerating flagged slots only
        rebuild_history = HistoryManager(token_window=20, time_window_sec=10.0)
        previous: Optional[ClipAnalysis] = None

        for index, slot in enumerate(slots):
            if slot["clip_id"] not in flagged:
                new_slots.append(slot)
                cand = slot["candidate"]
                rebuild_history.record(
                    transition=cand.transition.name,
                    motion=cand.motion.motion,
                    effects=list(cand.effect_stack or []),
                    color_grade=cand.color_grade.look,
                    duration=float(slot["timeline_end"] - slot["timeline_start"]),
                    speed=float(cand.speed or 1.0),
                    timeline_start=float(slot["timeline_start"]),
                    clip_id=str(slot["clip_id"]),
                    story_section=str(slot["phase"]),
                    music_section=str(slot["music_section"]),
                )
                previous = slot["analysis"]
                continue

            duration = float(slot["timeline_end"] - slot["timeline_start"])
            entry_before = len(decision_trace.entries) if decision_trace is not None else 0
            replacement = self._decide_slot(
                analysis=slot["analysis"],
                profile=profile,
                history=rebuild_history,
                phase=str(slot["phase"]),
                remaining=duration + 0.01,
                timeline_t=float(slot["timeline_start"]),
                music_start=timeline_plan.music_start,
                beat_times=[
                    timeline_plan.music_start + float(slot["timeline_start"]),
                    timeline_plan.music_start + float(slot["timeline_end"]),
                ],
                is_first=(index == 0),
                previous_analysis=previous,
                apply_grade=apply_grade,
                rng=rng,
                clip_index=index,
                decision_trace=decision_trace,
                regenerated=True,
            )
            if replacement is None:
                new_slots.append(slot)
                previous = slot["analysis"]
                continue
            # Preserve original timeline window — segment length stays stable
            replacement["timeline_start"] = slot["timeline_start"]
            replacement["timeline_end"] = slot["timeline_end"]
            replacement["clip_id"] = slot["clip_id"]
            replacement["candidate"] = replacement["candidate"].model_copy(
                update={"duration": duration}
            )
            new_slots.append(replacement)
            if decision_trace is not None and len(decision_trace.entries) > entry_before:
                regen_trace.append(decision_trace.entries[-1])
            cand = replacement["candidate"]
            rebuild_history.record(
                transition=cand.transition.name,
                motion=cand.motion.motion,
                effects=list(cand.effect_stack or []),
                color_grade=cand.color_grade.look,
                duration=duration,
                speed=float(cand.speed or 1.0),
                timeline_start=float(replacement["timeline_start"]),
                clip_id=str(replacement["clip_id"]),
                story_section=str(replacement["phase"]),
                music_section=str(replacement["music_section"]),
            )
            previous = replacement["analysis"]

        plan = self.builder.build_from_slots(
            style_id=timeline_plan.style_id,
            profile_id=timeline_plan.profile_id,
            music_start=timeline_plan.music_start,
            slots=new_slots,
            color_grade=timeline_plan.color_grade,
            project_id=timeline_plan.project_id,
            meta={
                **timeline_plan.meta,
                "critic_regen": True,
                "regen_mode": "segment_scoped",
                "regen_flagged": sorted(flagged),
            },
        )
        report = self.critic.critique(plan, profile=profile)
        return plan, report, regen_trace
