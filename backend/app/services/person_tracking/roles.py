"""
Assign Bride / Groom / Family / Guests roles within the current project.

Roles are heuristic story labels for editing continuity — not legal/biometric
identity. Step catalog hints bias assignment; prominence fills the rest.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Set

from app.services.person_tracking.models import PersonRole, PersonTrack, ROLE_ORDER


def _step_role_hints(step_id: Optional[str]) -> Dict[str, float]:
    """Soft priors from event-step catalog IDs."""
    sid = (step_id or "").lower()
    hints: Dict[str, float] = {
        PersonRole.BRIDE.value: 0.0,
        PersonRole.GROOM.value: 0.0,
        PersonRole.FAMILY.value: 0.0,
        PersonRole.GUESTS.value: 0.0,
    }
    if "bride" in sid:
        hints[PersonRole.BRIDE.value] = 1.0
    if "groom" in sid:
        hints[PersonRole.GROOM.value] = 1.0
    if "family" in sid or "prep" in sid or "blessing" in sid:
        hints[PersonRole.FAMILY.value] = 0.85
    if any(k in sid for k in ("guest", "public", "crowd", "group", "arrival")):
        hints[PersonRole.GUESTS.value] = 0.8
    if "birthday" in sid or "cake" in sid or "star" in sid:
        # Birthday hero ≈ primary subject; map to bride slot for continuity API
        hints[PersonRole.BRIDE.value] = max(hints[PersonRole.BRIDE.value], 0.7)
        hints[PersonRole.FAMILY.value] = max(hints[PersonRole.FAMILY.value], 0.4)
    if "couple" in sid or "marriage" in sid or "stage" in sid or "rounding" in sid:
        hints[PersonRole.BRIDE.value] = max(hints[PersonRole.BRIDE.value], 0.55)
        hints[PersonRole.GROOM.value] = max(hints[PersonRole.GROOM.value], 0.55)
    return hints


def assign_roles(
    tracks: Sequence[PersonTrack],
    *,
    step_id: Optional[str] = None,
    event_type: Optional[str] = None,
) -> List[PersonTrack]:
    """
    Mutate-copy tracks with Bride/Groom/Family/Guests roles.

    Within-project only: uses recurrence + prominence + step hints.
    """
    if not tracks:
        return []

    ranked = sorted(tracks, key=lambda t: t.prominence, reverse=True)
    hints = _step_role_hints(step_id)
    et = (event_type or "").lower()

    assigned: Dict[str, str] = {}
    confidence: Dict[str, float] = {}
    used_roles: Set[str] = set()

    def _claim(track: PersonTrack, role: str, conf: float) -> None:
        if track.person_id in assigned:
            return
        if role in (PersonRole.BRIDE.value, PersonRole.GROOM.value) and role in used_roles:
            return
        assigned[track.person_id] = role
        confidence[track.person_id] = conf
        used_roles.add(role)

    # 1) Strong step bias: claim top track(s) for hinted primary roles
    if hints[PersonRole.BRIDE.value] >= 0.7 and ranked:
        _claim(ranked[0], PersonRole.BRIDE.value, 0.75 + 0.15 * ranked[0].prominence)
    if hints[PersonRole.GROOM.value] >= 0.7:
        pick = next((t for t in ranked if t.person_id not in assigned), None)
        if pick is not None:
            _claim(pick, PersonRole.GROOM.value, 0.75 + 0.15 * pick.prominence)

    # 2) Wedding / couple defaults: top two recurring people → bride & groom
    couple_event = et in ("wedding", "") or hints[PersonRole.BRIDE.value] > 0 or hints[PersonRole.GROOM.value] > 0
    if couple_event:
        primaries = [t for t in ranked if t.appearance_count >= 2 or t.prominence >= 0.35]
        if PersonRole.BRIDE.value not in used_roles and primaries:
            _claim(primaries[0], PersonRole.BRIDE.value, 0.55 + 0.3 * primaries[0].prominence)
        if PersonRole.GROOM.value not in used_roles and len(primaries) >= 2:
            _claim(primaries[1], PersonRole.GROOM.value, 0.5 + 0.3 * primaries[1].prominence)

    # 3) Family: mid-prominence recurring tracks (not already couple)
    family_candidates = [
        t
        for t in ranked
        if t.person_id not in assigned
        and t.appearance_count >= 2
        and t.prominence >= 0.22
    ]
    family_budget = 3 if hints[PersonRole.FAMILY.value] >= 0.5 else 2
    for t in family_candidates[:family_budget]:
        _claim(t, PersonRole.FAMILY.value, 0.45 + 0.25 * t.prominence)

    # 4) Remaining → guests
    for t in ranked:
        if t.person_id not in assigned:
            _claim(t, PersonRole.GUESTS.value, 0.35 + 0.2 * t.prominence)

    out: List[PersonTrack] = []
    for t in tracks:
        role = assigned.get(t.person_id, PersonRole.GUESTS.value)
        out.append(
            PersonTrack(
                person_id=t.person_id,
                role=role,
                role_confidence=float(confidence.get(t.person_id, 0.3)),
                observation_ids=list(t.observation_ids),
                video_ids=list(t.video_ids),
                scene_ids=list(t.scene_ids),
                appearance_count=t.appearance_count,
                mean_area=t.mean_area,
                mean_centrality=t.mean_centrality,
                prominence=t.prominence,
                prototype_embedding=list(t.prototype_embedding),
            )
        )
    # Stable sort by role priority then prominence
    role_rank = {r: i for i, r in enumerate(ROLE_ORDER)}
    out.sort(key=lambda t: (role_rank.get(t.role, 99), -t.prominence))
    return out
