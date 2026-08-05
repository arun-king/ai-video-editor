"""
Match face observations into stable project-local person IDs.

Matching is greedy clustering by cosine similarity of project-local
appearance embeddings. No external gallery / face-recognition DB is used.
"""

from __future__ import annotations

from typing import Dict, List, Sequence

from app.services.person_tracking.embeddings import cosine_similarity, mean_embedding
from app.services.person_tracking.models import FaceObservation, PersonTrack


DEFAULT_MATCH_THRESHOLD = 0.82


def cluster_observations(
    observations: Sequence[FaceObservation],
    *,
    match_threshold: float = DEFAULT_MATCH_THRESHOLD,
) -> List[PersonTrack]:
    """
    Assign stable ``person_NNN`` IDs within the current project observation set.

    Larger / more central observations seed tracks first so prominent people
    absorb weaker matches.
    """
    if not observations:
        return []

    ordered = sorted(
        observations,
        key=lambda o: (o.area * 0.65 + o.centrality * 0.35),
        reverse=True,
    )

    # track_id -> list of observations
    clusters: List[List[FaceObservation]] = []
    prototypes: List[List[float]] = []

    for obs in ordered:
        best_i = -1
        best_sim = -1.0
        for i, proto in enumerate(prototypes):
            sim = cosine_similarity(obs.embedding, proto)
            if sim > best_sim:
                best_sim = sim
                best_i = i
        if best_i >= 0 and best_sim >= match_threshold:
            clusters[best_i].append(obs)
            # Update prototype toward mean of cluster
            prototypes[best_i] = mean_embedding([o.embedding for o in clusters[best_i]])
        else:
            clusters.append([obs])
            prototypes.append(list(obs.embedding))

    tracks: List[PersonTrack] = []
    for idx, members in enumerate(clusters, start=1):
        person_id = f"person_{idx:03d}"
        video_ids = sorted({m.video_id for m in members})
        scene_ids = sorted({m.scene_id for m in members if m.scene_id})
        mean_area = sum(m.area for m in members) / len(members)
        mean_cent = sum(m.centrality for m in members) / len(members)
        cross_video = min(1.0, (len(video_ids) - 1) * 0.35)
        prominence = (
            0.35 * min(1.0, len(members) / 8.0)
            + 0.30 * min(1.0, mean_area / 0.08)
            + 0.20 * mean_cent
            + 0.15 * cross_video
        )
        tracks.append(
            PersonTrack(
                person_id=person_id,
                observation_ids=[m.observation_id for m in members],
                video_ids=video_ids,
                scene_ids=scene_ids,
                appearance_count=len(members),
                mean_area=mean_area,
                mean_centrality=mean_cent,
                prominence=prominence,
                prototype_embedding=mean_embedding([m.embedding for m in members]),
            )
        )

    # Re-number by prominence so person_001 is most prominent
    tracks.sort(key=lambda t: t.prominence, reverse=True)
    remapped: List[PersonTrack] = []
    for idx, track in enumerate(tracks, start=1):
        remapped.append(
            PersonTrack(
                person_id=f"person_{idx:03d}",
                role=track.role,
                role_confidence=track.role_confidence,
                observation_ids=track.observation_ids,
                video_ids=track.video_ids,
                scene_ids=track.scene_ids,
                appearance_count=track.appearance_count,
                mean_area=track.mean_area,
                mean_centrality=track.mean_centrality,
                prominence=track.prominence,
                prototype_embedding=track.prototype_embedding,
            )
        )
    return remapped


def observation_to_person_map(
    tracks: Sequence[PersonTrack],
) -> Dict[str, str]:
    """Map observation_id → person_id."""
    out: Dict[str, str] = {}
    for track in tracks:
        for oid in track.observation_ids:
            out[oid] = track.person_id
    return out
