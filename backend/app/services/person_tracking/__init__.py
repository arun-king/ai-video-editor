"""
Person Tracking package.

Detect recurring people across clips inside one uploaded project, assign
stable IDs and Bride/Groom/Family/Guests roles, and expose continuity to
the Story Planner.

See INTEGRATION.md for wiring points. Does not modify TimelinePlan or rendering.
"""

from __future__ import annotations

from app.services.person_tracking.models import (
    FaceObservation,
    PersonContinuity,
    PersonRole,
    PersonTrack,
    ProjectPersonGraph,
)
from app.services.person_tracking.tracker import (
    save_person_graph,
    track_project_people,
    track_project_people_safe,
)

__all__ = [
    "FaceObservation",
    "PersonContinuity",
    "PersonRole",
    "PersonTrack",
    "ProjectPersonGraph",
    "track_project_people",
    "track_project_people_safe",
    "save_person_graph",
]
