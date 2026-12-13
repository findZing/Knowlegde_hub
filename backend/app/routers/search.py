"""Global and `[[` autocomplete search router."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.routers.deps import get_current_actor
from app.schemas.common import ActorContext
from app.schemas.search import SearchResponse
from app.services.search_service import SearchService

router = APIRouter(tags=["search"])


@router.get("/search", response_model=SearchResponse)
async def search_knowledge(
    q: str = Query(min_length=1, max_length=300),
    scope: Literal["current_project", "my_projects", "shared", "all"] = Query(default="all"),
    project_id: UUID | None = Query(default=None),
    types: str | None = Query(default=None),
    mode: Literal["hybrid", "fts", "semantic"] = Query(default="hybrid"),
    limit: int = Query(default=20, ge=1, le=100),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> SearchResponse:
    """Search across projects, storage sources, articles, and visual boards."""
    type_list = [t.strip() for t in types.split(",") if t.strip()] if types else None
    return await SearchService(db).search(
        actor,
        query=q,
        scope=scope,
        project_id=project_id,
        types=type_list,
        mode=mode,
        limit=limit,
    )
