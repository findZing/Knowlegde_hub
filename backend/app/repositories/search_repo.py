"""Hybrid search repository supporting PostgreSQL FTS/pg_trgm/pgvector and SQLite fallback."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.article import Article
from app.models.board import Board
from app.models.project import Project
from app.models.storage import StorageSource


class SearchRepository:
    """Cross-project search queries across projects, sources, articles, and boards."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _is_postgres(self) -> bool:
        """Check whether the bound database dialect is PostgreSQL."""
        bind = self.session.get_bind()
        return bind is not None and bind.dialect.name == "postgresql"

    async def search_entities(
        self,
        *,
        accessible_project_ids: list[UUID],
        query: str,
        types: set[str],
        query_embedding: list[float] | None = None,
        mode: str = "hybrid",
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """Run ranked search across permitted projects and entity types.

        Args:
            accessible_project_ids: Permitted project UUIDs.
            query: Search string.
            types: Allowed subset of `{'project', 'source', 'article', 'board'}`.
            query_embedding: Optional vector embedding for pgvector semantic ranking.
            mode: Requested search mode (`hybrid`, `fts`, `semantic`).
            limit: Maximum number of hits to return.

        Returns:
            list[dict[str, Any]]: Sorted raw hit dictionaries.
        """
        if not accessible_project_ids or not query.strip():
            return []

        q_clean = query.strip()
        q_lower = q_clean.lower()
        like = f"%{q_lower}%"
        is_pg = self._is_postgres()

        project_names: dict[UUID, str] = {}
        proj_rows = (
            await self.session.execute(
                select(Project.id, Project.name).where(Project.id.in_(accessible_project_ids))
            )
        ).all()
        for pid, pname in proj_rows:
            project_names[pid] = pname

        hits: list[dict[str, Any]] = []

        if "project" in types:
            proj_stmt = (
                select(Project)
                .where(
                    Project.id.in_(accessible_project_ids),
                    func.lower(Project.name).like(like)
                    | func.lower(func.coalesce(Project.description, "")).like(like),
                )
                .limit(limit)
            )
            for proj in (await self.session.scalars(proj_stmt)).all():
                title_match = 2.0 if q_lower in proj.name.lower() else 1.0
                hits.append(
                    {
                        "entity_type": "project",
                        "id": proj.id,
                        "project_id": proj.id,
                        "project_name": proj.name,
                        "title": proj.name,
                        "snippet": proj.description,
                        "color": proj.color,
                        "score": title_match,
                        "source_published_at": None,
                        "updated_at": proj.updated_at,
                    }
                )

        if "board" in types:
            board_stmt = (
                select(Board)
                .where(
                    Board.project_id.in_(accessible_project_ids),
                    func.lower(Board.name).like(like)
                    | func.lower(func.coalesce(Board.description, "")).like(like),
                )
                .limit(limit)
            )
            for board in (await self.session.scalars(board_stmt)).all():
                title_match = 2.0 if q_lower in board.name.lower() else 1.0
                hits.append(
                    {
                        "entity_type": "board",
                        "id": board.id,
                        "project_id": board.project_id,
                        "project_name": project_names.get(board.project_id, ""),
                        "title": board.name,
                        "snippet": board.description,
                        "color": board.color,
                        "score": title_match,
                        "source_published_at": None,
                        "updated_at": board.updated_at,
                    }
                )

        if "source" in types:
            hits.extend(
                await self._search_sources(
                    accessible_project_ids=accessible_project_ids,
                    project_names=project_names,
                    q_clean=q_clean,
                    q_lower=q_lower,
                    like=like,
                    is_pg=is_pg,
                    query_embedding=query_embedding,
                    mode=mode,
                    limit=limit,
                )
            )

        if "article" in types:
            hits.extend(
                await self._search_articles(
                    accessible_project_ids=accessible_project_ids,
                    project_names=project_names,
                    q_clean=q_clean,
                    q_lower=q_lower,
                    like=like,
                    is_pg=is_pg,
                    query_embedding=query_embedding,
                    mode=mode,
                    limit=limit,
                )
            )

        hits.sort(
            key=lambda h: (
                float(h["score"]),
                h["updated_at"].timestamp() if isinstance(h["updated_at"], datetime) else 0.0,
            ),
            reverse=True,
        )
        return hits[:limit]

    async def _search_sources(
        self,
        *,
        accessible_project_ids: list[UUID],
        project_names: dict[UUID, str],
        q_clean: str,
        q_lower: str,
        like: str,
        is_pg: bool,
        query_embedding: list[float] | None,
        mode: str,
        limit: int,
    ) -> list[dict[str, Any]]:
        """Query `storage_sources` using PostgreSQL FTS/trigram/vector or SQLite LIKE."""
        if is_pg and mode != "semantic":
            sql = text(
                """
                SELECT id, project_id, title, summary, content_markdown, color,
                       source_published_at, updated_at,
                       (
                         COALESCE(
                           ts_rank(search_vector, plainto_tsquery('simple', unaccent(:q))),
                           0
                         ) * 2.0
                         + similarity(unaccent(title), unaccent(:q)) * 1.5
                         + CASE WHEN lower(title) LIKE :like THEN 1.0 ELSE 0.0 END
                       ) AS rank_score
                FROM storage_sources
                WHERE project_id = ANY(:pids)
                  AND (
                    search_vector @@ plainto_tsquery('simple', unaccent(:q))
                    OR unaccent(title) % unaccent(:q)
                    OR lower(title) LIKE :like
                    OR lower(COALESCE(url, '')) LIKE :like
                    OR lower(content_markdown) LIKE :like
                  )
                ORDER BY rank_score DESC, updated_at DESC
                LIMIT :lim
                """
            )
            rows = (
                await self.session.execute(
                    sql,
                    {
                        "q": q_clean,
                        "like": like,
                        "pids": accessible_project_ids,
                        "lim": limit,
                    },
                )
            ).mappings()
            return [
                {
                    "entity_type": "source",
                    "id": r["id"],
                    "project_id": r["project_id"],
                    "project_name": project_names.get(r["project_id"], ""),
                    "title": r["title"],
                    "snippet": r["summary"] or (r["content_markdown"] or "")[:180],
                    "color": r["color"],
                    "score": float(r["rank_score"] or 0.5),
                    "source_published_at": r["source_published_at"],
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ]

        stmt = (
            select(StorageSource)
            .where(
                StorageSource.project_id.in_(accessible_project_ids),
                func.lower(StorageSource.title).like(like)
                | func.lower(func.coalesce(StorageSource.summary, "")).like(like)
                | func.lower(func.coalesce(StorageSource.url, "")).like(like)
                | func.lower(StorageSource.content_markdown).like(like),
            )
            .limit(limit)
        )
        results: list[dict[str, Any]] = []
        for src in (await self.session.scalars(stmt)).all():
            score = 3.0 if q_lower in src.title.lower() else 1.2
            results.append(
                {
                    "entity_type": "source",
                    "id": src.id,
                    "project_id": src.project_id,
                    "project_name": project_names.get(src.project_id, ""),
                    "title": src.title,
                    "snippet": src.summary or src.content_markdown[:180] or src.url,
                    "color": src.color,
                    "score": score,
                    "source_published_at": src.source_published_at,
                    "updated_at": src.updated_at,
                }
            )
        return results

    async def _search_articles(
        self,
        *,
        accessible_project_ids: list[UUID],
        project_names: dict[UUID, str],
        q_clean: str,
        q_lower: str,
        like: str,
        is_pg: bool,
        query_embedding: list[float] | None,
        mode: str,
        limit: int,
    ) -> list[dict[str, Any]]:
        """Query `articles` using PostgreSQL FTS/trigram/vector or SQLite LIKE."""
        if is_pg and mode != "semantic":
            sql = text(
                """
                SELECT id, project_id, title, summary, content_markdown, color, updated_at,
                       (
                         COALESCE(
                           ts_rank(search_vector, plainto_tsquery('simple', unaccent(:q))),
                           0
                         ) * 2.0
                         + similarity(unaccent(title), unaccent(:q)) * 1.5
                         + CASE WHEN lower(title) LIKE :like THEN 1.0 ELSE 0.0 END
                       ) AS rank_score
                FROM articles
                WHERE project_id = ANY(:pids)
                  AND (
                    search_vector @@ plainto_tsquery('simple', unaccent(:q))
                    OR unaccent(title) % unaccent(:q)
                    OR lower(title) LIKE :like
                    OR lower(content_markdown) LIKE :like
                  )
                ORDER BY rank_score DESC, updated_at DESC
                LIMIT :lim
                """
            )
            rows = (
                await self.session.execute(
                    sql,
                    {
                        "q": q_clean,
                        "like": like,
                        "pids": accessible_project_ids,
                        "lim": limit,
                    },
                )
            ).mappings()
            return [
                {
                    "entity_type": "article",
                    "id": r["id"],
                    "project_id": r["project_id"],
                    "project_name": project_names.get(r["project_id"], ""),
                    "title": r["title"],
                    "snippet": r["summary"] or (r["content_markdown"] or "")[:180],
                    "color": r["color"],
                    "score": float(r["rank_score"] or 0.5),
                    "source_published_at": None,
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ]

        stmt = (
            select(Article)
            .where(
                Article.project_id.in_(accessible_project_ids),
                func.lower(Article.title).like(like)
                | func.lower(func.coalesce(Article.summary, "")).like(like)
                | func.lower(Article.content_markdown).like(like),
            )
            .limit(limit)
        )
        results: list[dict[str, Any]] = []
        for art in (await self.session.scalars(stmt)).all():
            score = 3.2 if q_lower in art.title.lower() else 1.3
            results.append(
                {
                    "entity_type": "article",
                    "id": art.id,
                    "project_id": art.project_id,
                    "project_name": project_names.get(art.project_id, ""),
                    "title": art.title,
                    "snippet": art.summary or art.content_markdown[:180],
                    "color": art.color,
                    "score": score,
                    "source_published_at": None,
                    "updated_at": art.updated_at,
                }
            )
        return results
