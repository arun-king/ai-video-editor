"""Canonical cinematic rules for key wedding moments."""

from __future__ import annotations

from typing import Dict

from app.services.cinematic_rules.models import CinematicMoment, CinematicRule


CINEMATIC_RULES: Dict[str, CinematicRule] = {
    CinematicMoment.EMOTIONAL.value: CinematicRule(
        moment=CinematicMoment.EMOTIONAL.value,
        label="Emotional Moments",
        prefer_transition_categories=("soft", "luxury"),
        avoid_transition_categories=("flash", "dynamic"),
        prefer_motions=("hold", "slow_zoom", "gentle_zoom", "soft_drift"),
        avoid_motions=("punch_zoom", "dynamic_zoom", "zoom_out"),
        prefer_pacing="slow",
        prefer_duration_sec=3.6,
        prefer_speed=1.0,
        avoid_effects=("shake", "flash_white", "zoom_blur"),
        weight=1.0,
        description="Tears, vows energy, quiet emotion — favor soft grammar via scores.",
    ),
    CinematicMoment.EYE_CONTACT.value: CinematicRule(
        moment=CinematicMoment.EYE_CONTACT.value,
        label="Eye Contact",
        prefer_transition_categories=("soft", "luxury", "cinematic"),
        avoid_transition_categories=("flash",),
        prefer_motions=("hold", "slow_zoom", "gentle_zoom"),
        avoid_motions=("punch_zoom", "dynamic_zoom", "pan_left", "pan_right"),
        prefer_pacing="slow",
        prefer_duration_sec=3.2,
        prefer_speed=1.0,
        avoid_effects=("shake", "flash_white"),
        weight=0.95,
        description="Hold the gaze — soft cuts and still/slow motion score higher.",
    ),
    CinematicMoment.HUGS.value: CinematicRule(
        moment=CinematicMoment.HUGS.value,
        label="Hugs",
        prefer_transition_categories=("soft", "luxury"),
        avoid_transition_categories=("flash", "dynamic"),
        prefer_motions=("hold", "soft_drift", "gentle_zoom", "slow_zoom"),
        avoid_motions=("punch_zoom", "dynamic_zoom"),
        prefer_pacing="slow",
        prefer_duration_sec=3.4,
        prefer_speed=0.95,
        avoid_effects=("shake", "flash_white", "zoom_blur"),
        weight=0.9,
        description="Embrace moments — linger with soft transitions and gentle motion.",
    ),
    CinematicMoment.RING_EXCHANGE.value: CinematicRule(
        moment=CinematicMoment.RING_EXCHANGE.value,
        label="Ring Exchange",
        prefer_transition_categories=("soft", "luxury", "cinematic"),
        avoid_transition_categories=("flash", "dynamic"),
        prefer_motions=("hold", "gentle_zoom", "slow_zoom"),
        avoid_motions=("punch_zoom", "dynamic_zoom", "zoom_out"),
        prefer_pacing="slow",
        prefer_duration_sec=3.5,
        prefer_speed=1.0,
        avoid_effects=("shake", "flash_white"),
        weight=1.05,
        description="Detail-critical moment — reward stable, soft, longer candidates.",
    ),
    CinematicMoment.BRIDE_ENTRY.value: CinematicRule(
        moment=CinematicMoment.BRIDE_ENTRY.value,
        label="Bride Entry",
        prefer_transition_categories=("soft", "luxury"),
        avoid_transition_categories=("flash",),
        prefer_motions=("slow_zoom", "soft_drift", "gentle_zoom", "film_push", "hold"),
        avoid_motions=("punch_zoom", "dynamic_zoom"),
        prefer_pacing="slow",
        prefer_duration_sec=3.7,
        prefer_speed=1.0,
        avoid_effects=("shake", "flash_white", "zoom_blur"),
        weight=1.1,
        description="Bridal entrance — cinematic slow build via score preference.",
    ),
    CinematicMoment.FIRST_DANCE.value: CinematicRule(
        moment=CinematicMoment.FIRST_DANCE.value,
        label="First Dance",
        prefer_transition_categories=("soft", "cinematic", "luxury"),
        avoid_transition_categories=("flash",),
        prefer_motions=("soft_drift", "slow_zoom", "gentle_zoom", "film_push", "hold"),
        avoid_motions=("punch_zoom",),
        prefer_pacing="medium",
        prefer_duration_sec=3.0,
        duration_tolerance_sec=1.0,
        prefer_speed=1.0,
        avoid_effects=("shake", "flash_white"),
        weight=1.0,
        description="First dance — romantic energy, not party-cut chaos.",
    ),
}


def get_rule(moment: str) -> CinematicRule | None:
    return CINEMATIC_RULES.get((moment or "").strip().lower())
