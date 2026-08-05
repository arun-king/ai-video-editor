"""
Anti-Repetition Engine — reweights candidate scores for variety.

Responsibility
--------------
Penalize repeated transitions, camera motions, effects, and repetitive
pacing. Support:

- Cooldowns
- Probability decay
- Diversity bonuses
- Distribution balancing

The engine **modifies candidate scores** only. It does not select the
winning edit, does not build a Timeline Plan, and does not render.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from app.services.decision_engine.anti_repetition.models import (
    AdjustedCandidate,
    AntiRepetitionConfig,
    ScoreAdjustment,
)
from app.services.decision_engine.candidates.models import EditCandidate, ScoredCandidate
from app.services.decision_engine.history import EditHistory, duration_band
from app.services.decision_engine.history_manager.manager import HistoryManager
from app.services.decision_engine.profiles import StyleProfile
from app.services.decision_engine.shared.history_view import HistoryView as _HistoryView


class AntiRepetitionEngine:
    """Applies anti-repetition score adjustments — never chooses an edit."""

    def __init__(self, config: Optional[AntiRepetitionConfig] = None) -> None:
        self.config = config or AntiRepetitionConfig()

    def reweight(
        self,
        scored: Sequence[Union[ScoredCandidate, EditCandidate, Tuple[Any, float]]],
        history: Optional[Union[HistoryManager, EditHistory]] = None,
        *,
        profile: Optional[StyleProfile] = None,
    ) -> List[AdjustedCandidate]:
        """Return candidates with adjusted scores (sorted high → low).

        Does not pick a winner — callers still decide how to sample/commit.
        """
        history = history or HistoryManager()
        view = _HistoryView(history)
        adjusted: List[AdjustedCandidate] = []

        for item in scored:
            candidate, original_score, scored_obj = self._unpack(item)
            adjustment = self._adjust_one(candidate, view, profile=profile)
            new_score = original_score + adjustment.total_delta
            new_score = max(self.config.min_score, min(self.config.max_score, new_score))
            adjustment.total_delta = round(new_score - original_score, 4)
            adjusted.append(
                AdjustedCandidate(
                    candidate=candidate,
                    original_score=round(float(original_score), 4),
                    adjusted_score=round(float(new_score), 4),
                    adjustment=adjustment,
                    scored=scored_obj,
                )
            )

        adjusted.sort(key=lambda row: row.adjusted_score, reverse=True)
        return adjusted

    def apply(
        self,
        scored: Sequence[ScoredCandidate],
        history: Optional[Union[HistoryManager, EditHistory]] = None,
        *,
        profile: Optional[StyleProfile] = None,
    ) -> List[ScoredCandidate]:
        """Reweight and return ``ScoredCandidate`` copies with updated ``final_score``.

        Breakdown keeps original scorer fields; anti-repetition delta is not
        merged into breakdown (see ``reweight`` for full adjustment detail).
        """
        rows = self.reweight(scored, history, profile=profile)
        out: List[ScoredCandidate] = []
        for row in rows:
            if row.scored is not None:
                out.append(
                    row.scored.model_copy(update={"final_score": row.adjusted_score})
                )
            else:
                # Minimal scored shell when only EditCandidate was supplied
                from app.services.decision_engine.candidates.models import ScoreBreakdown

                out.append(
                    ScoredCandidate(
                        candidate=row.candidate,
                        final_score=row.adjusted_score,
                        breakdown=ScoreBreakdown(
                            story_match=0.0,
                            music_match=0.0,
                            emotion_match=0.0,
                            visual_continuity=0.0,
                            style_match=0.0,
                            variety=0.0,
                            camera_stability=0.0,
                            highlight_importance=0.0,
                            weighted_positive=row.original_score,
                            total_penalties=max(0.0, -row.adjustment.total_delta),
                            final_score=row.adjusted_score,
                        ),
                    )
                )
        return out

    # ── Dimension helpers (score modifiers, not hard filters) ───

    def filter_motions(
        self,
        scored: Sequence[Tuple[Any, float]],
        history: Any,
    ) -> Sequence[Tuple[Any, float]]:
        """Down-weight motion repeats; does not drop candidates."""
        return self._reweight_pairs(scored, history, focus="motion")

    def filter_transitions(
        self,
        scored: Sequence[Tuple[Any, float]],
        history: Any,
    ) -> Sequence[Tuple[Any, float]]:
        """Down-weight transition repeats; does not drop candidates."""
        return self._reweight_pairs(scored, history, focus="transition")

    def filter_effects(
        self,
        scored: Sequence[Tuple[Any, float]],
        history: Any,
        caps: dict,
    ) -> Sequence[Tuple[Any, float]]:
        """Down-weight effect repeats / cap pressure; does not drop candidates."""
        return self._reweight_pairs(scored, history, focus="effect", effect_caps=caps)

    def adjust_duration_bias(self, history: Any) -> dict:
        """Return pacing bias hints when duration-band streaks grow too long."""
        view = _HistoryView(history or HistoryManager())
        streak = view.duration_band_streak()
        last_band = view.last_duration_band()
        prefer_shift = streak >= self.config.pacing_cooldown and last_band is not None
        return {
            "last_band": last_band,
            "streak": streak,
            "prefer_shift": prefer_shift,
            "penalty_if_same_band": (
                self.config.pacing_penalty * self._decay(1)
                if prefer_shift
                else 0.0
            ),
        }

    # ── Core adjustment ─────────────────────────────────────────

    def _adjust_one(
        self,
        candidate: EditCandidate,
        view: "_HistoryView",
        *,
        profile: Optional[StyleProfile],
    ) -> ScoreAdjustment:
        cfg = self.config
        reasons: List[str] = []

        t_pen = self._cooldown_decay_penalty(
            token=candidate.transition.name,
            recent=view.recent_transitions(),
            cooldown=cfg.transition_cooldown,
            base=cfg.transition_penalty,
            label="transition",
            reasons=reasons,
        )
        m_pen = self._cooldown_decay_penalty(
            token=candidate.motion.motion,
            recent=view.recent_motions(),
            cooldown=cfg.motion_cooldown,
            base=cfg.motion_penalty,
            label="motion",
            reasons=reasons,
        )
        e_pen = self._effect_penalties(candidate, view, profile, reasons)
        p_pen = self._pacing_penalty(candidate, view, reasons)

        dist_pen, dist_bonus = self._distribution_balance(candidate, view, reasons)
        div_bonus = self._diversity_bonus(candidate, view, reasons)

        total = -t_pen - m_pen - e_pen - p_pen - dist_pen + dist_bonus + div_bonus
        return ScoreAdjustment(
            transition_penalty=round(t_pen, 4),
            motion_penalty=round(m_pen, 4),
            effect_penalty=round(e_pen, 4),
            pacing_penalty=round(p_pen, 4),
            distribution_penalty=round(dist_pen, 4),
            diversity_bonus=round(div_bonus, 4),
            distribution_bonus=round(dist_bonus, 4),
            total_delta=round(total, 4),
            reasons=reasons,
        )

    def _cooldown_decay_penalty(
        self,
        *,
        token: str,
        recent: Sequence[str],
        cooldown: int,
        base: float,
        label: str,
        reasons: List[str],
    ) -> float:
        if not recent or not token or cooldown <= 0:
            return 0.0
        penalty = 0.0
        # recent is oldest→newest; distance 1 = last item
        for distance, value in enumerate(reversed(list(recent)), start=1):
            if value != token:
                continue
            if distance > cooldown:
                # Outside cooldown: still mild decayed pressure for heavy reuse
                weight = self._decay(distance) * 0.35
            else:
                weight = self._decay(distance)
            penalty += base * weight
            reasons.append(f"{label}_repeat:{token}@-{distance}")
            # Adjacent repeat dominates; keep accumulating softer older hits
        return min(base * 2.5, penalty)

    def _effect_penalties(
        self,
        candidate: EditCandidate,
        view: "_HistoryView",
        profile: Optional[StyleProfile],
        reasons: List[str],
    ) -> float:
        if not candidate.effect_stack:
            return 0.0
        cfg = self.config
        recent_flat = view.recent_effects()
        # Per-clip recent effect lists (last N decisions)
        recent_by_clip = view.recent_effect_stacks(cfg.effect_cooldown)
        penalty = 0.0
        caps = dict(profile.effect_caps) if profile is not None else {}

        for fx in candidate.effect_stack:
            # Cooldown against recent clip stacks
            for distance, stack in enumerate(reversed(recent_by_clip), start=1):
                if fx in stack and distance <= cfg.effect_cooldown:
                    penalty += cfg.effect_penalty * self._decay(distance)
                    reasons.append(f"effect_repeat:{fx}@-{distance}")
                    break
            # Soft pressure if effect appears often in flattened recent window
            if recent_flat.count(fx) >= 2:
                penalty += cfg.effect_penalty * 0.25 * self._decay(2)
                reasons.append(f"effect_density:{fx}")
            cap = caps.get(fx)
            if cap is not None and view.effect_fraction(fx) >= cap:
                penalty += cfg.effect_penalty * 1.25
                reasons.append(f"effect_cap:{fx}")
        return min(cfg.effect_penalty * 3.0, penalty)

    def _pacing_penalty(
        self,
        candidate: EditCandidate,
        view: "_HistoryView",
        reasons: List[str],
    ) -> float:
        cfg = self.config
        band = duration_band(candidate.duration)
        streak = view.duration_band_streak()
        last_band = view.last_duration_band()
        penalty = 0.0

        if last_band is None:
            return 0.0

        if band == last_band:
            # Cooldown on repetitive pacing
            steps = min(streak, max(cfg.pacing_cooldown, 1))
            for distance in range(1, steps + 1):
                penalty += cfg.pacing_penalty * self._decay(distance)
            if streak >= cfg.pacing_cooldown:
                reasons.append(f"pacing_streak:{band}x{streak}")
            else:
                reasons.append(f"pacing_repeat:{band}")

        # Average-duration pull: far from recent average when streaky
        avg = view.average_duration()
        if avg > 0 and streak >= 2:
            rel = abs(candidate.duration - avg) / max(avg, 0.5)
            if rel < 0.12:
                penalty += cfg.pacing_penalty * 0.5
                reasons.append("pacing_near_average")
        return min(cfg.pacing_penalty * 3.0, penalty)

    def _distribution_balance(
        self,
        candidate: EditCandidate,
        view: "_HistoryView",
        reasons: List[str],
    ) -> Tuple[float, float]:
        cfg = self.config
        if view.size() < 3:
            return 0.0, 0.0

        pen = 0.0
        bonus = 0.0

        t_dist = view.transition_distribution()
        m_dist = view.motion_distribution()
        # Uniform share ≈ 1/unique; if unknown, use 1/max(5, keys)
        t_share = t_dist.get(candidate.transition.name, 0.0)
        m_share = m_dist.get(candidate.motion.motion, 0.0)
        t_uniform = 1.0 / max(5, len(t_dist) or 5)
        m_uniform = 1.0 / max(5, len(m_dist) or 5)

        if t_share > t_uniform + cfg.distribution_excess_margin:
            pen += cfg.distribution_penalty * (t_share - t_uniform)
            reasons.append(f"transition_overused:{candidate.transition.name}")
        elif candidate.transition.name not in t_dist or t_share < t_uniform * 0.5:
            bonus += cfg.distribution_underuse_bonus
            reasons.append(f"transition_underused:{candidate.transition.name}")

        if m_share > m_uniform + cfg.distribution_excess_margin:
            pen += cfg.distribution_penalty * (m_share - m_uniform)
            reasons.append(f"motion_overused:{candidate.motion.motion}")
        elif candidate.motion.motion not in m_dist or m_share < m_uniform * 0.5:
            bonus += cfg.distribution_underuse_bonus * 0.75
            reasons.append(f"motion_underused:{candidate.motion.motion}")

        # Effect density balancing: stacks when density already high
        density = view.effect_density()
        if candidate.effect_stack and density >= 0.75:
            pen += cfg.distribution_penalty * 0.5
            reasons.append("effect_density_high")
        elif not candidate.effect_stack and density >= 0.75:
            bonus += cfg.distribution_underuse_bonus * 0.5
            reasons.append("clean_frame_balances_density")

        return min(0.35, pen), min(0.2, bonus)

    def _diversity_bonus(
        self,
        candidate: EditCandidate,
        view: "_HistoryView",
        reasons: List[str],
    ) -> float:
        cfg = self.config
        last = view.last_record_tokens()
        if last is None:
            return 0.0

        last_t, last_m, last_fx, last_band = last
        diffs = 0
        if candidate.transition.name != last_t:
            diffs += 1
        if candidate.motion.motion != last_m:
            diffs += 1
        if set(candidate.effect_stack) != set(last_fx):
            diffs += 1
        if duration_band(candidate.duration) != last_band:
            diffs += 1

        if diffs >= 4:
            reasons.append("full_diversity_bonus")
            return cfg.full_diversity_bonus
        if diffs >= 2:
            reasons.append(f"diversity_bonus:dims={diffs}")
            return cfg.diversity_bonus * (diffs / 3.0)
        return 0.0

    def _decay(self, distance: int) -> float:
        """Probability decay weight for a repeat at ``distance`` steps back."""
        return float(self.config.decay_rate) ** max(0, distance - 1)

    def _unpack(
        self,
        item: Union[ScoredCandidate, EditCandidate, Tuple[Any, float]],
    ) -> Tuple[EditCandidate, float, Optional[ScoredCandidate]]:
        if isinstance(item, ScoredCandidate):
            return item.candidate, float(item.final_score), item
        if isinstance(item, EditCandidate):
            return item, 0.5, None
        if isinstance(item, tuple) and len(item) == 2:
            cand, score = item
            if isinstance(cand, EditCandidate):
                return cand, float(score), None
            if isinstance(cand, ScoredCandidate):
                return cand.candidate, float(score), cand
        raise TypeError(f"Unsupported scored item type: {type(item)!r}")

    def _reweight_pairs(
        self,
        scored: Sequence[Tuple[Any, float]],
        history: Any,
        *,
        focus: str,
        effect_caps: Optional[dict] = None,
    ) -> List[Tuple[Any, float]]:
        view = _HistoryView(history or HistoryManager())
        profile = None
        if effect_caps:
            # Lightweight stand-in for cap lookups only
            profile = type("P", (), {"effect_caps": dict(effect_caps)})()

        out: List[Tuple[Any, float]] = []
        for cand, score in scored:
            if isinstance(cand, EditCandidate):
                adj = self._adjust_one(cand, view, profile=profile)
                # Focus methods emphasize one dimension by zeroing unrelated bonuses
                delta = adj.total_delta
                if focus == "motion":
                    delta = -adj.motion_penalty + adj.diversity_bonus * 0.25
                elif focus == "transition":
                    delta = -adj.transition_penalty + adj.diversity_bonus * 0.25
                elif focus == "effect":
                    delta = -adj.effect_penalty
                out.append((cand, max(self.config.min_score, float(score) + delta)))
            else:
                # Token-only pairs e.g. (motion_name, weight)
                token = str(cand)
                if focus == "motion":
                    pen = self._cooldown_decay_penalty(
                        token=token,
                        recent=view.recent_motions(),
                        cooldown=self.config.motion_cooldown,
                        base=self.config.motion_penalty,
                        label="motion",
                        reasons=[],
                    )
                    out.append((cand, max(0.0, float(score) - pen)))
                elif focus == "transition":
                    # cand may be (category, name, dur)
                    name = token
                    if isinstance(cand, tuple) and len(cand) >= 2:
                        name = str(cand[1])
                    pen = self._cooldown_decay_penalty(
                        token=name,
                        recent=view.recent_transitions(),
                        cooldown=self.config.transition_cooldown,
                        base=self.config.transition_penalty,
                        label="transition",
                        reasons=[],
                    )
                    out.append((cand, max(0.0, float(score) - pen)))
                else:
                    pen = self._cooldown_decay_penalty(
                        token=token,
                        recent=view.recent_effects(),
                        cooldown=self.config.effect_cooldown,
                        base=self.config.effect_penalty,
                        label="effect",
                        reasons=[],
                    )
                    out.append((cand, max(0.0, float(score) - pen)))
        out.sort(key=lambda row: row[1], reverse=True)
        return out
