"""
Candidate Generator — legal option expansion for analyzed clips.

Responsibility
--------------
For every analyzed clip, emit 5–10 valid editing candidates that obey the
active Style Profile. Each candidate carries:

- Transition
- Motion
- Effect Stack
- Color Grade
- Duration
- Speed

Applies hard legality only (palette membership, profile pacing bounds,
source-length caps). Does not rank candidates, apply history bias, or
commit a final choice — that is Candidate Scorer / selectors later.
"""

from __future__ import annotations

from typing import List, Optional, Sequence, Tuple

from app.services.decision_engine.candidates.models import EditCandidate
from app.services.decision_engine.candidates.palettes import (
    SPEED_REALTIME,
    SPEED_SLOW_MO,
    TRANSITION_CATALOG,
)
from app.services.decision_engine.models import ClipAnalysis
from app.services.decision_engine.profiles import StyleProfile, get_profile
from app.services.decision_engine.timeline_plan.models import (
    CameraMotionSpec,
    ColorGradeSpec,
    TransitionSpec,
)

MIN_CANDIDATES = 5
MAX_CANDIDATES = 10
DEFAULT_CANDIDATES = 8


class CandidateGenerator:
    """Expands Style Profile–legal edit candidates for analyzed clips.

    Generation only — never selects a winner.
    """

    def generate(
        self,
        analysis: ClipAnalysis,
        profile: StyleProfile | str,
        *,
        count: int = DEFAULT_CANDIDATES,
        is_first: bool = False,
        remaining: Optional[float] = None,
    ) -> List[EditCandidate]:
        """Generate 5–10 valid editing candidates for one analyzed clip.

        Parameters
        ----------
        analysis:
            Clip analysis from the Analysis stage.
        profile:
            Active ``StyleProfile`` or style id string.
        count:
            Desired candidate count (clamped to 5–10).
        is_first:
            When True, every candidate uses a no-op incoming transition.
        remaining:
            Optional remaining music budget (seconds) to cap duration.
        """
        style = self._resolve_profile(profile)
        target = max(MIN_CANDIDATES, min(MAX_CANDIDATES, int(count)))

        transitions = self._transition_pool(style, is_first=is_first)
        motions = self._motion_pool(style)
        effect_stacks = self._effect_stack_pool(style)
        grades = self._color_pool(style)
        durations = self.durations(
            style,
            remaining=remaining if remaining is not None else style.max_dur,
            source_length=analysis.duration,
        )
        speeds = self._speed_pool(style)

        candidates: List[EditCandidate] = []
        seen: set[tuple] = set()
        # Lattice walk — diversify across pools without ranking
        guard = 0
        idx = 0
        while len(candidates) < target and guard < target * 12:
            guard += 1
            t_cat, t_name, t_dur = transitions[idx % len(transitions)]
            motion_name, intensity = motions[idx % len(motions)]
            stack = effect_stacks[idx % len(effect_stacks)]
            grade = grades[idx % len(grades)]
            duration = durations[idx % len(durations)]
            speed = speeds[idx % len(speeds)]

            # Soft legality: slow-mo speed only with empty or soft stacks
            if speed < 0.95 and stack and any(x in ("shake", "flash_white", "zoom_blur") for x in stack):
                speed = SPEED_REALTIME

            candidate = EditCandidate(
                candidate_id=f"{analysis.clip_id}::cand-{len(candidates)}",
                clip_id=analysis.clip_id,
                transition=TransitionSpec(
                    name=t_name,
                    category=t_cat,
                    duration_sec=t_dur,
                ),
                motion=CameraMotionSpec(motion=motion_name, intensity=intensity),
                effect_stack=list(stack),
                color_grade=grade.model_copy(deep=True),
                duration=float(duration),
                speed=float(speed),
            )
            sig = candidate.signature()
            if sig not in seen:
                seen.add(sig)
                candidates.append(candidate)
            idx += 1

        # If pools were tiny, pad with intensity / duration variants
        pad = 0
        while len(candidates) < MIN_CANDIDATES and pad < 20:
            base = candidates[pad % max(1, len(candidates))] if candidates else None
            if base is None:
                # Absolute fallback from profile preferred look
                candidates.append(
                    EditCandidate(
                        candidate_id=f"{analysis.clip_id}::cand-0",
                        clip_id=analysis.clip_id,
                        transition=TransitionSpec(
                            name="none" if is_first else "hard_cut",
                            category="none" if is_first else "dynamic",
                            duration_sec=0.0,
                        ),
                        motion=CameraMotionSpec(
                            motion=style.motion_palette[0] if style.motion_palette else "hold",
                            intensity=style.motion_intensity[0],
                        ),
                        effect_stack=[],
                        color_grade=ColorGradeSpec(
                            look=style.grade_look if style.grade_strength > 0 else "none",
                            strength=style.grade_strength if style.grade_strength > 0 else 0.0,
                            scope="timeline" if not style.allow_per_clip_grade else "clip",
                        ),
                        duration=min(style.preferred_dur, max(style.min_dur, analysis.duration)),
                        speed=SPEED_REALTIME,
                    )
                )
                break
            lo, hi = style.motion_intensity
            variant = base.model_copy(deep=True)
            variant.candidate_id = f"{analysis.clip_id}::cand-{len(candidates)}"
            variant.motion = CameraMotionSpec(
                motion=base.motion.motion,
                intensity=round(lo + (hi - lo) * ((pad + 1) / (MIN_CANDIDATES + 1)), 3),
            )
            mid = style.min_dur + (style.max_dur - style.min_dur) * ((pad + 1) / (MIN_CANDIDATES + 1))
            variant.duration = round(
                min(max(style.min_dur, mid), style.max_dur, analysis.duration),
                3,
            )
            if variant.signature() not in seen:
                seen.add(variant.signature())
                candidates.append(variant)
            pad += 1

        return candidates[:target]

    def generate_for_clips(
        self,
        analyses: Sequence[ClipAnalysis],
        profile: StyleProfile | str,
        *,
        count: int = DEFAULT_CANDIDATES,
        remaining: Optional[float] = None,
    ) -> dict[str, List[EditCandidate]]:
        """Generate candidates for every analyzed clip. Does not pick winners."""
        style = self._resolve_profile(profile)
        out: dict[str, List[EditCandidate]] = {}
        for i, analysis in enumerate(analyses):
            out[analysis.clip_id] = self.generate(
                analysis,
                style,
                count=count,
                is_first=(i == 0),
                remaining=remaining,
            )
        return out

    # ── Dimension pools (hard legality only) ────────────────────

    def transitions(self, profile: StyleProfile | str) -> Sequence[Tuple[str, str, float]]:
        """Return legal ``(category, name, duration_sec)`` tuples."""
        return self._transition_pool(self._resolve_profile(profile), is_first=False)

    def motions(self, profile: StyleProfile | str) -> Sequence[Tuple[str, float]]:
        """Return legal ``(motion, intensity)`` pairs."""
        return self._motion_pool(self._resolve_profile(profile))

    def effects(self, profile: StyleProfile | str) -> Sequence[Tuple[str, ...]]:
        """Return legal effect stacks (including the empty stack)."""
        return self._effect_stack_pool(self._resolve_profile(profile))

    def durations(
        self,
        profile: StyleProfile | str,
        *,
        remaining: float,
        source_length: float,
    ) -> Sequence[float]:
        """Return legal duration samples within pacing and media limits."""
        style = self._resolve_profile(profile)
        upper = min(style.max_dur, max(0.05, float(source_length)))
        if remaining is not None:
            upper = min(upper, max(0.05, float(remaining)))
        lower = min(style.min_dur, upper)
        preferred = min(max(lower, style.preferred_dur), upper)

        samples = [lower, preferred, upper]
        # Intermediates for diversity inside bounds
        if upper > lower + 0.05:
            samples.append(round(lower + (upper - lower) * 0.33, 3))
            samples.append(round(lower + (upper - lower) * 0.66, 3))

        uniq: List[float] = []
        for value in samples:
            v = round(float(value), 3)
            if v <= 0:
                continue
            if uniq and abs(uniq[-1] - v) < 1e-6:
                continue
            if v not in uniq:
                uniq.append(v)
        return uniq or [round(preferred, 3)]

    def color_looks(self, profile: StyleProfile | str) -> Sequence[ColorGradeSpec]:
        """Return legal color-grade specs for the style profile."""
        return self._color_pool(self._resolve_profile(profile))

    # ── Internal pool builders ──────────────────────────────────

    def _resolve_profile(self, profile: StyleProfile | str) -> StyleProfile:
        if isinstance(profile, StyleProfile):
            return profile
        return get_profile(str(profile))

    def _transition_pool(
        self,
        style: StyleProfile,
        *,
        is_first: bool,
    ) -> List[Tuple[str, str, float]]:
        if is_first:
            return [("none", "none", 0.0)]
        pool: List[Tuple[str, str, float]] = []
        seen: set[str] = set()
        for category in style.transition_categories:
            for name, dur in TRANSITION_CATALOG.get(category, [("hard_cut", 0.0)]):
                if name in seen:
                    continue
                seen.add(name)
                pool.append((category, name, float(dur)))
        return pool or [("dynamic", "hard_cut", 0.0)]

    def _motion_pool(self, style: StyleProfile) -> List[Tuple[str, float]]:
        lo, hi = style.motion_intensity
        mid = round((lo + hi) / 2.0, 3)
        intensities = [round(lo, 3), mid, round(hi, 3)]
        pool: List[Tuple[str, float]] = []
        for i, motion in enumerate(style.motion_palette):
            pool.append((motion, intensities[i % len(intensities)]))
        # Ensure at least a few intensity variants on the first motion
        if style.motion_palette:
            primary = style.motion_palette[0]
            for intensity in intensities:
                pair = (primary, intensity)
                if pair not in pool:
                    pool.append(pair)
        return pool or [("hold", 1.0)]

    def _effect_stack_pool(self, style: StyleProfile) -> List[Tuple[str, ...]]:
        tokens = [
            t.strip().lower()
            for t in style.effect_palette
            if t and str(t).strip().lower() not in ("", "none")
        ]
        stacks: List[Tuple[str, ...]] = [tuple()]  # clean frame always legal
        for token in tokens:
            stacks.append((token,))
        # Optional two-effect stacks from first tokens (still profile-legal)
        if len(tokens) >= 2:
            stacks.append((tokens[0], tokens[1]))
        return stacks

    def _color_pool(self, style: StyleProfile) -> List[ColorGradeSpec]:
        if style.grade_strength <= 0.05:
            return [ColorGradeSpec(look="none", strength=0.0, scope="none")]

        primary = ColorGradeSpec(
            look=style.grade_look,
            strength=float(style.grade_strength),
            scope="timeline" if not style.allow_per_clip_grade else "clip",
        )
        pool = [primary]
        if style.allow_per_clip_grade:
            pool.append(
                ColorGradeSpec(
                    look=style.grade_look,
                    strength=round(max(0.0, style.grade_strength * 0.7), 3),
                    scope="clip",
                )
            )
            pool.append(ColorGradeSpec(look="none", strength=0.0, scope="none"))
        else:
            # Profile forbids per-clip deviation — only the timeline look is legal
            pool.append(
                ColorGradeSpec(
                    look=style.grade_look,
                    strength=round(min(1.0, style.grade_strength), 3),
                    scope="timeline",
                )
            )
        # Deduplicate by look+strength+scope
        uniq: List[ColorGradeSpec] = []
        seen: set[tuple] = set()
        for grade in pool:
            key = (grade.look, round(grade.strength, 3), grade.scope)
            if key not in seen:
                seen.add(key)
                uniq.append(grade)
        return uniq

    def _speed_pool(self, style: StyleProfile) -> List[float]:
        speeds = [SPEED_REALTIME]
        slow_cap = float(style.effect_caps.get("slow_mo", 0.0) or 0.0)
        if slow_cap > 0:
            speeds.append(SPEED_SLOW_MO)
        return speeds
