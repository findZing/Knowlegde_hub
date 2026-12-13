"""Article, link graph, revision, and media repository."""

from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.article import Article, ArticleLink, ArticleRevision, ArticleTag
from app.models.project import MediaAsset


class ArticleRepository:
    """Data-access methods for articles, outgoing/incoming links, revisions, and media."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, project_id: UUID, article_id: UUID) -> Article | None:
        """Fetch an article within a project with tags eager-loaded."""
        stmt = (
            select(Article)
            .options(selectinload(Article.tags))
            .where(Article.project_id == project_id, Article.id == article_id)
        )
        return await self.session.scalar(stmt)

    async def get_by_id_any_project(self, article_id: UUID) -> Article | None:
        """Fetch an article by UUID regardless of project (caller checks access)."""
        stmt = select(Article).options(selectinload(Article.tags)).where(Article.id == article_id)
        return await self.session.scalar(stmt)

    async def list_articles(
        self,
        project_id: UUID,
        *,
        folder_filter: str | None = None,
        tag_ids: list[UUID] | None = None,
        query: str | None = None,
        pinned_only: bool = False,
        sort: str = "updated_at",
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Article], int]:
        """List articles in a project with folder, tag, and text filters."""
        stmt = (
            select(Article)
            .options(selectinload(Article.tags))
            .where(Article.project_id == project_id)
        )

        if folder_filter == "unfiled":
            stmt = stmt.where(Article.folder_id.is_(None))
        elif folder_filter == "pinned" or pinned_only:
            stmt = stmt.where(Article.is_pinned.is_(True))
        elif folder_filter and folder_filter != "all":
            stmt = stmt.where(Article.folder_id == UUID(folder_filter))

        if tag_ids:
            stmt = stmt.where(
                Article.id.in_(select(ArticleTag.article_id).where(ArticleTag.tag_id.in_(tag_ids)))
            )
        if query and query.strip():
            like = f"%{query.strip().lower()}%"
            stmt = stmt.where(
                func.lower(Article.title).like(like)
                | func.lower(func.coalesce(Article.summary, "")).like(like)
                | func.lower(Article.content_markdown).like(like)
            )

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = int(await self.session.scalar(count_stmt) or 0)

        sort_options: dict[str, ColumnElement[Any]] = {
            "updated_at": Article.updated_at.desc(),
            "created_at": Article.created_at.desc(),
            "title": Article.title.asc(),
        }
        sort_col = sort_options.get(sort, Article.updated_at.desc())

        stmt = stmt.order_by(Article.is_pinned.desc(), sort_col).offset(offset).limit(limit)
        items = list((await self.session.scalars(stmt)).all())
        return items, total

    async def replace_outgoing_links(
        self, source_article_id: UUID, new_links: list[ArticleLink]
    ) -> None:
        """Delete existing outgoing links for an article and insert refreshed ones."""
        await self.session.execute(
            delete(ArticleLink).where(ArticleLink.source_article_id == source_article_id)
        )
        for link in new_links:
            self.session.add(link)

    async def list_outgoing_links(self, article_id: UUID) -> list[ArticleLink]:
        """List all parsed outgoing links from an article."""
        stmt = (
            select(ArticleLink)
            .where(ArticleLink.source_article_id == article_id)
            .order_by(ArticleLink.created_at.asc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def list_backlinks(
        self, target_article_id: UUID, accessible_project_ids: list[UUID]
    ) -> list[tuple[ArticleLink, Article]]:
        """List incoming links pointing to `target_article_id` from accessible projects."""
        if not accessible_project_ids:
            return []
        stmt = (
            select(ArticleLink, Article)
            .join(Article, Article.id == ArticleLink.source_article_id)
            .where(
                ArticleLink.target_type == "article",
                ArticleLink.target_article_id == target_article_id,
                Article.project_id.in_(accessible_project_ids),
            )
        )
        rows = (await self.session.execute(stmt)).all()
        return [(row[0], row[1]) for row in rows]

    async def list_project_links(self, project_id: UUID) -> list[ArticleLink]:
        """List all outgoing article links originating in a project."""
        stmt = select(ArticleLink).where(ArticleLink.source_project_id == project_id)
        return list((await self.session.scalars(stmt)).all())

    async def list_revisions(self, article_id: UUID) -> list[ArticleRevision]:
        """List revision snapshots for an article in descending version order."""
        stmt = (
            select(ArticleRevision)
            .where(ArticleRevision.article_id == article_id)
            .order_by(ArticleRevision.version.desc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def get_revision(self, article_id: UUID, version: int) -> ArticleRevision | None:
        """Fetch a specific revision version for an article."""
        stmt = select(ArticleRevision).where(
            ArticleRevision.article_id == article_id,
            ArticleRevision.version == version,
        )
        return await self.session.scalar(stmt)

    async def get_media_asset(self, asset_id: UUID) -> MediaAsset | None:
        """Fetch an uploaded media asset by UUID."""
        return await self.session.get(MediaAsset, asset_id)
