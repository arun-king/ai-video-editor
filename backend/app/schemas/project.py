"""Project-related Pydantic schemas."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.project import ProjectStatus


class ProjectCreate(BaseModel):
    """Schema for creating a new project."""

    title: str = Field(..., min_length=1, max_length=300)
    description: Optional[str] = None


class ProjectUpdate(BaseModel):
    """Schema for updating a project."""

    title: Optional[str] = Field(None, min_length=1, max_length=300)
    description: Optional[str] = None
    thumbnail_url: Optional[str] = None


class ProjectResponse(BaseModel):
    """Project data returned from the API."""

    id: UUID
    owner_id: UUID
    title: str
    description: Optional[str] = None
    status: ProjectStatus
    thumbnail_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProjectListResponse(BaseModel):
    """Lightweight project data for list views."""

    id: UUID
    title: str
    status: ProjectStatus
    thumbnail_url: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}
