"""Nested folder schemas shared across `storage`, `articles`, and `boards`."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class FolderCreateRequest(BaseModel):
    """Payload to create a folder inside a project module."""

    module: Literal["storage", "articles", "boards"]
    parent_id: UUID | None = None
    name: str = Field(min_length=1, max_length=140)
    color: str = "neutral"
    icon: str | None = Field(default=None, max_length=48)
    sort_order: int = 0


class FolderUpdateRequest(BaseModel):
    """Payload to rename, recolor, reorder, or reparent a folder."""

    name: str | None = Field(default=None, min_length=1, max_length=140)
    parent_id: UUID | None = None
    move_to_root: bool = False
    color: str | None = None
    icon: str | None = Field(default=None, max_length=48)
    sort_order: int | None = None


class FolderResponse(BaseModel):
    """Folder node returned in flat list or nested tree responses."""

    id: UUID
    project_id: UUID
    module: str
    parent_id: UUID | None = None
    name: str
    color: str
    icon: str | None = None
    sort_order: int
    item_count: int = 0
    children: list["FolderResponse"] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


FolderResponse.model_rebuild()
