"""Attach person continuity onto Scenes and ClipAnalysis for Story Planner."""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, Iterable, List, Optional, Sequence

from app.services.person_tracking.models import (
    FaceObservation,
    PersonContinuity,
    PersonRole,
    PersonTrack,
    ProjectPersonGraph,
    empty_continuity,
    merge_role_lists,
)
from app.services.timeline.models import Scene


def _continuity_from_tracks(tracks: Sequence[PersonTrack]) -> PersonContinuity:
    if not tracks:
        return empty_continuity()

    person_ids = [t.person_id for t in tracks]
    roles = merge_role_lists([t.role for t in tracks])
    role_weights: Dict[str, float] = defaultdict(float)
    for t in tracks:
        role_weights[t.role] += max(0.05, t.prominence)

    total = sum(role_weights.values()) or 1.0
    role_weights = {k: float(v) / total for k, v in role_weights.items()}

    has_bride = PersonRole.BRIDE.value in roles
    has_groom = PersonRole.GROOM.value in roles
    has_family = PersonRole.FAMILY.value in roles
    has_guests = PersonRole.GUESTS.value in roles
    couple = has_bride and has_groom

    primary = roles[0] if roles else None
    if couple:
        primary = PersonRole.BRIDE.value

    continuity_score = 0.0
    if has_bride:
        continuity_score += 0.35
    if has_groom:
        continuity_score += 0.35
    if couple:
        continuity_score += 0.15
    if has_family:
        continuity_score += 0.1
    if has_guests:
        continuity_score += 0.05
    continuity_score += 0.1 * min(1.0, sum(t.appearance_count for t in tracks) / 10.0)

    return PersonContinuity(
        person_ids=person_ids,
        roles=roles,
        has_bride=has_bride,
        has_groom=has_groom,
        has_family=has_family,
        has_guests=has_guests,
        primary_role=primary,
        continuity_score=min(1.0, continuity_score),
        role_weights=dict(role_weights),
        couple_present=couple,
    )


def build_scene_continuity(
    *,
    scenes: Sequence[Scene],
    tracks: Sequence[PersonTrack],
    observations: Sequence[FaceObservation],
) -> Dict[str, PersonContinuity]:
    """Map each scene_id → PersonContinuity from overlapping observations."""
    obs_to_person: Dict[str, str] = {}
    track_by_id = {t.person_id: t for t in tracks}
    for t in tracks:
        for oid in t.observation_ids:
            obs_to_person[oid] = t.person_id

    scene_people: Dict[str, set[str]] = defaultdict(set)
    for obs in observations:
        if not obs.scene_id:
            continue
        pid = obs_to_person.get(obs.observation_id)
        if pid:
            scene_people[obs.scene_id].add(pid)

    for t in tracks:
        for sid in t.scene_ids:
            scene_people[sid].add(t.person_id)

    out: Dict[str, PersonContinuity] = {}
    for sc in scenes:
        pids = scene_people.get(str(sc.id), set())
        local_tracks = [track_by_id[p] for p in pids if p in track_by_id]
        out[str(sc.id)] = _continuity_from_tracks(local_tracks)
    return out


def apply_continuity_to_scenes(
    scenes: Sequence[Scene],
    scene_persons: Dict[str, PersonContinuity],
) -> List[Scene]:
    """
    Enrich Scene objects with person_ids / person_roles / continuity fields.

    Does not touch TimelinePlan.
    """
    for sc in scenes:
        cont = scene_persons.get(str(sc.id)) or empty_continuity()
        sc.person_ids = list(cont.person_ids)
        sc.person_roles = list(cont.roles)
        sc.person_continuity = float(cont.continuity_score)
        sc.has_bride = bool(cont.has_bride)
        sc.has_groom = bool(cont.has_groom)
        sc.has_family = bool(cont.has_family)
        sc.has_guests = bool(cont.has_guests)
        sc.couple_present = bool(cont.couple_present)
    return list(scenes)


def continuity_for_analysis(
    graph: Optional[ProjectPersonGraph],
    *,
    clip_id: str,
    person_ids: Optional[Iterable[str]] = None,
) -> PersonContinuity:
    """Resolve PersonContinuity for a clip from the project graph / explicit IDs."""
    if graph is not None and clip_id in graph.scene_persons:
        return graph.scene_persons[clip_id]
    if graph is not None and person_ids:
        tracks = [t for t in graph.tracks if t.person_id in set(person_ids)]
        return _continuity_from_tracks(tracks)
    return empty_continuity()
