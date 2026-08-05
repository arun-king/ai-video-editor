"""Projects endpoints — CRUD for wedding video projects."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from app.api.deps import DBSession
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.project import ProjectCreate, ProjectListResponse, ProjectResponse, ProjectUpdate
from app.services.demo_project import ensure_demo_user
from app.services.project_service import ProjectService

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.get("", response_model=PaginatedResponse[ProjectListResponse])
def list_projects(
    db: DBSession,
    page: int = 1,
    page_size: int = 20,
):
    """Return all projects for the local demo user (paginated)."""
    user = ensure_demo_user(db)
    service = ProjectService(db)
    skip = (page - 1) * page_size
    items = service.get_by_owner(user.id, skip=skip, limit=page_size)
    total = service.count_by_owner(user.id)
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=-(-total // page_size),  # ceiling division
    )


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, db: DBSession):
    """Create a new project under the local demo user (auth disabled)."""
    user = ensure_demo_user(db)
    service = ProjectService(db)
    return service.create(user.id, payload)


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(project_id: UUID, db: DBSession):
    """Get a single project by ID."""
    user = ensure_demo_user(db)
    service = ProjectService(db)
    project = service.get(project_id)
    if not project or project.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: UUID,
    payload: ProjectUpdate,
    db: DBSession,
):
    """Update project metadata."""
    user = ensure_demo_user(db)
    service = ProjectService(db)
    project = service.get(project_id)
    if not project or project.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found")
    return service.update(project, payload)


@router.delete("/{project_id}", response_model=MessageResponse)
def delete_project(project_id: UUID, db: DBSession):
    """Delete a project and all its associated data."""
    user = ensure_demo_user(db)
    service = ProjectService(db)
    project = service.get(project_id)
    if not project or project.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found")
    service.delete(project)
    return MessageResponse(message="Project deleted successfully")
