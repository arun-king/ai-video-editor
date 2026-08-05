"""Project service — CRUD operations for projects."""

from typing import List, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.project import Project
from app.schemas.project import ProjectCreate, ProjectUpdate


class ProjectService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, owner_id: UUID, data: ProjectCreate) -> Project:
        project = Project(owner_id=owner_id, **data.model_dump())
        self.db.add(project)
        self.db.commit()
        self.db.refresh(project)
        return project

    def get(self, project_id: UUID) -> Optional[Project]:
        return self.db.get(Project, project_id)

    def get_by_owner(
        self, owner_id: UUID, skip: int = 0, limit: int = 20
    ) -> List[Project]:
        return (
            self.db.query(Project)
            .filter(Project.owner_id == owner_id)
            .order_by(Project.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def count_by_owner(self, owner_id: UUID) -> int:
        return self.db.query(Project).filter(Project.owner_id == owner_id).count()

    def update(self, project: Project, data: ProjectUpdate) -> Project:
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(project, field, value)
        self.db.commit()
        self.db.refresh(project)
        return project

    def delete(self, project: Project) -> None:
        self.db.delete(project)
        self.db.commit()
