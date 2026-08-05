"""
Timeline Builder — assembles the executable TimelinePlan.

Converts committed per-clip choices into frozen edit intent. Does not
call FFmpeg, invent creative fields, or re-run selectors.
"""

from __future__ import annotations

from typing import Any, List, Optional, Sequence

from app.services.decision_engine.timeline_plan.models import (
    BeatAlignment,
    CameraMotionSpec,
    ColorGradeSpec,
    TimelineClipPlan,
    TimelinePlan,
    TransitionSpec,
)


class TimelineBuilder:
    """Builds a ``TimelinePlan`` from committed clip slots."""

    def build_from_slots(
        self,
        *,
        style_id: str,
        profile_id: str,
        music_start: float,
        slots: Sequence[dict],
        color_grade: Optional[ColorGradeSpec] = None,
        project_id: Optional[str] = None,
        meta: Optional[dict] = None,
    ) -> TimelinePlan:
        """
        Assemble a TimelinePlan from slot dicts.

        Each slot must include:
        ``analysis``, ``candidate``, ``phase``, ``music_section``,
        ``timeline_start``, ``timeline_end``, ``beat_start``, ``beat_end``,
        ``beat_strength``, ``confidence`` (optional).
        """
        clips: List[TimelineClipPlan] = []
        for index, slot in enumerate(slots):
            clips.append(self._slot_to_clip(slot, index=index))

        grade = color_grade or ColorGradeSpec(look="none", strength=0.0, scope="none")
        duration = max((c.end_time for c in clips), default=0.0)
        return TimelinePlan(
            style_id=style_id,
            profile_id=profile_id,
            music_start=float(music_start or 0.0),
            duration=float(duration),
            color_grade=grade,
            clips=clips,
            project_id=project_id,
            meta=dict(meta or {}),
        )

    def build(
        self,
        *,
        style_id: str,
        profile_id: str,
        music_start: float,
        story: Any,
        grade: Any,
        decisions: Sequence[Any],
        meta: Any = None,
    ) -> TimelinePlan:
        """Compatibility entry — ``decisions`` are slot dicts."""
        color = grade if isinstance(grade, ColorGradeSpec) else None
        if color is None and grade is not None:
            color = ColorGradeSpec(
                look=str(getattr(grade, "look", "none") or "none"),
                strength=float(getattr(grade, "strength", 0.0) or 0.0),
                scope=str(getattr(grade, "scope", "none") or "none"),
            )
        return self.build_from_slots(
            style_id=style_id,
            profile_id=profile_id,
            music_start=music_start,
            slots=list(decisions or []),
            color_grade=color,
            meta=meta if isinstance(meta, dict) else {},
        )

    def append_clip(self, plan: TimelinePlan, decision: Any) -> TimelinePlan:
        """Append one slot dict onto an existing plan."""
        clip = self._slot_to_clip(decision, index=len(plan.clips))
        clips = list(plan.clips) + [clip]
        return plan.model_copy(
            update={
                "clips": clips,
                "duration": max(c.end_time for c in clips),
            }
        )

    def from_clip_plans(
        self,
        *,
        style_id: str,
        profile_id: str,
        music_start: float,
        clips: Sequence[TimelineClipPlan],
        color_grade: Any = None,
        meta: Any = None,
    ) -> TimelinePlan:
        grade = color_grade if isinstance(color_grade, ColorGradeSpec) else ColorGradeSpec()
        clip_list = list(clips)
        return TimelinePlan(
            style_id=style_id,
            profile_id=profile_id,
            music_start=float(music_start or 0.0),
            duration=max((c.end_time for c in clip_list), default=0.0),
            color_grade=grade,
            clips=clip_list,
            meta=dict(meta or {}),
        )

    def _slot_to_clip(self, slot: dict, *, index: int) -> TimelineClipPlan:
        analysis = slot["analysis"]
        candidate = slot["candidate"]
        timeline_start = float(slot["timeline_start"])
        timeline_end = float(slot["timeline_end"])
        duration = max(0.05, timeline_end - timeline_start)
        source_start = float(analysis.source_start)
        speed = float(candidate.speed or 1.0)
        # Slow-mo needs less source to fill the slot; realtime/fast needs ≥ slot length.
        src_span = duration * speed if speed < 0.98 else duration * max(1.0, speed)
        src_span = max(0.05, src_span)
        source_end = min(float(analysis.source_end), source_start + src_span)
        if source_end <= source_start:
            source_end = source_start + src_span

        beat_start = float(slot.get("beat_start", timeline_start))
        beat_end = float(slot.get("beat_end", timeline_end))
        beat_strength = float(slot.get("beat_strength", 1.0))
        confidence = float(slot.get("confidence", candidate_score_confidence(slot)))

        return TimelineClipPlan(
            clip_id=str(slot.get("clip_id") or f"{analysis.clip_id}#{index}"),
            start_time=round(timeline_start, 3),
            end_time=round(timeline_end, 3),
            story_section=str(slot.get("phase") or "ceremony"),
            music_section=str(slot.get("music_section") or "verse"),
            transition=TransitionSpec(
                name=candidate.transition.name,
                category=candidate.transition.category,
                duration_sec=float(candidate.transition.duration_sec or 0.0),
            ),
            camera_motion=CameraMotionSpec(
                motion=candidate.motion.motion,
                intensity=float(candidate.motion.intensity or 1.0),
            ),
            effects=list(candidate.effect_stack or []),
            color_grade=candidate.color_grade.model_copy(deep=True),
            speed=float(candidate.speed or 1.0),
            beat_alignment=BeatAlignment(
                beat_start=round(beat_start, 3),
                beat_end=round(max(beat_end, beat_start), 3),
                snapped=bool(slot.get("snapped", True)),
                beat_strength=beat_strength,
                offset_sec=float(slot.get("beat_offset", 0.0) or 0.0),
            ),
            confidence_score=max(0.0, min(1.0, confidence)),
            video_id=str(analysis.video_id or analysis.clip_id),
            source_start=round(source_start, 3),
            source_end=round(source_end, 3),
        )


def candidate_score_confidence(slot: dict) -> float:
    score = slot.get("adjusted_score")
    if score is None:
        score = slot.get("final_score")
    if score is None:
        return 0.55
    return max(0.0, min(1.0, float(score)))
