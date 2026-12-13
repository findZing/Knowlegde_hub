"""Cross-project hybrid search service (FTS + trigram + optional pgvector embeddings)."""

from typing import Literal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ForbiddenError
from app.repositories.project_repo import ProjectRepository
from app.repositories.search_repo import SearchRepository
from app.schemas.common import ActorContext
from app.schemas.search import SearchHitResponse, SearchResponse
from app.services.project_service import ProjectService


class SearchService:
    """Provide global `Cmd+K`, `[[` autocomplete, and MCP knowledge search."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = SearchRepository(session)
        self.project_repo = ProjectRepository(session)
        self.project_svc = ProjectService(session)

    async def search(
        self,
        actor: ActorContext,
        *,
        query: str,
        scope: Literal["current_project", "my_projects", "shared", "all"] = "all",
        project_id: UUID | None = None,
        types: list[str] | None = None,
        mode: Literal["hybrid", "fts", "semantic"] = "hybrid",
        limit: int = 20,
    ) -> SearchResponse:
        """Search permitted projects, storage sources, articles, and visual boards.

        Args:
            actor: Caller identity and MCP token restrictions.
            query: Search string.
            scope: Project scope filter (`current_project`, `my_projects`, `shared`, `all`).
            project_id: Optional active project UUID for `current_project` or cross-project flag.
            types: Allowed types subset (`project`, `source`, `article`, `board`).
            mode: Requested search mode (`hybrid`, `fts`, `semantic`).
            limit: Max results to return.

        Returns:
            SearchResponse: Ranked search hits.
        """
        if actor.scopes and "mcp:read" not in actor.scopes and "mcp:write" not in actor.scopes:
            raise ForbiddenError("MCP token lacks read permission.")

        accessible_pids = await self.project_repo.list_accessible_project_ids(actor)
        if scope == "current_project":
            if project_id is None:
                accessible_pids = []
            elif project_id in accessible_pids:
                accessible_pids = [project_id]
            else:
                await self.project_svc.require_access(actor, project_id, min_role="viewer")
        elif scope == "my_projects" and actor.user_id is not None:
            owned = await self.project_repo.list_projects_for_actor(actor, filter_mode="owned")
            accessible_pids = [p.id for p, _ in owned]
        elif scope == "shared" and actor.user_id is not None:
            shared = await self.project_repo.list_projects_for_actor(actor, filter_mode="shared")
            accessible_pids = [p.id for p, _ in shared]

        allowed_types = (
            set(types) & {"project", "source", "article", "board"}
            if types
            else {"project", "source", "article", "board"}
        )

        settings = get_settings()
        effective_mode: Literal["hybrid", "fts", "semantic"] = (
            mode if settings.EMBEDDING_ENABLED else "fts"
        )

        raw_hits = await self.repo.search_entities(
            accessible_project_ids=accessible_pids,
            query=query,
            types=allowed_types,
            mode=effective_mode,
            limit=limit,
        )

        items = [
            SearchHitResponse(
                entity_type=h["entity_type"],
                id=h["id"],
                project_id=h["project_id"],
                project_name=h["project_name"],
                title=h["title"],
                snippet=h["snippet"],
                color=h["color"],
                is_cross_project=bool(project_id and h["project_id"] != project_id),
                score=float(h["score"]),
                source_published_at=h["source_published_at"],
                updated_at=h["updated_at"],
            )
            for h in raw_hits
        ]
        return SearchResponse(
            query=query,
            mode_used=effective_mode,
            items=items,
            total=len(items),
        )
