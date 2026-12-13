"""Global and `[[` autocomplete search schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class SearchHitResponse(BaseModel):
    """Ranked search hit across projects, sources, articles, or boards."""

    entity_type: Literal["project", "source", "article", "board"]
    id: UUID
    project_id: UUID
    project_name: str
    title: str
    snippet: str | None = None
    color: str | None = None
    is_cross_project: bool = False
    score: float = 0.0
    source_published_at: datetime | None = None
    updated_at: datetime


class SearchResponse(BaseModel):
    """Search endpoint response payload."""

    query: str
    mode_used: Literal["hybrid", "fts", "semantic"]
    items: list[SearchHitResponse] = Field(default_factory=list)
    total: int = 0
