"""Common Pydantic schemas shared across the API."""

from datetime import datetime
from typing import Generic, List, Optional, TypeVar
from uuid import UUID

from pydantic import BaseModel

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated list response."""

    items: List[T]
    total: int
    page: int
    page_size: int
    pages: int


class MessageResponse(BaseModel):
    """Simple message response."""

    message: str


class IDResponse(BaseModel):
    """Response containing only an ID."""

    id: UUID


class TimestampMixin(BaseModel):
    """Mixin adding created_at/updated_at fields."""

    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
