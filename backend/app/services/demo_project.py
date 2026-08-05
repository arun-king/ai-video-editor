"""Helpers to auto-provision a local demo user/project when auth is disabled."""

from __future__ import annotations

import logging
import uuid

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.project import Project, ProjectStatus
from app.models.user import User, UserRole

logger = logging.getLogger(__name__)

DEMO_USER_ID = uuid.UUID("00000000-0000-4000-8000-000000000000")
DEMO_PROJECT_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")


def ensure_demo_user(db: Session) -> User:
    """Return the local demo user, creating it if missing."""
    user = db.get(User, DEMO_USER_ID)
    if user is not None:
        return user

    user = User(
        id=DEMO_USER_ID,
        email="demo@local.dev",
        username="demo",
        hashed_password=hash_password("demo-password"),
        full_name="Demo User",
        role=UserRole.EDITOR,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("Created demo user %s", DEMO_USER_ID)
    return user


def ensure_project(db: Session, project_id: str | None) -> uuid.UUID:
    """
    Resolve a project id for uploads.

    - Invalid / missing ids → fixed demo project UUID
    - Missing project row → create under a local demo user
    """
    try:
        pid = uuid.UUID(str(project_id)) if project_id else DEMO_PROJECT_ID
    except (ValueError, TypeError, AttributeError):
        logger.info("Invalid project_id %r — using demo project", project_id)
        pid = DEMO_PROJECT_ID

    existing = db.get(Project, pid)
    if existing is not None:
        return pid

    user = ensure_demo_user(db)

    project = Project(
        id=pid,
        owner_id=user.id,
        title="Demo Wedding Project",
        description="Auto-created for local development uploads",
        status=ProjectStatus.DRAFT,
    )
    db.add(project)
    db.commit()
    logger.info("Created project %s for uploads", pid)
    return pid
