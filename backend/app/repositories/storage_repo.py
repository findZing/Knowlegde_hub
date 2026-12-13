"""Storage sources, Kanban columns, crawled files, and extracted links repository."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.article import Article, ArticleLink
from app.models.storage import (
    StorageKanbanColumn,
    StorageSource,
    StorageSourceFile,
    StorageSourceLink,
    StorageSourceTag,
)


class StorageRepository:
    """Data-access methods for Storage Kanban columns, sources, and crawl artifacts."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_columns(self, project_id: UUID) -> list[StorageKanbanColumn]:
        """List Storage Kanban columns ordered by `sort_order`."""
        stmt = (
            select(StorageKanbanColumn)
            .where(StorageKanbanColumn.project_id == project_id)
            .order_by(StorageKanbanColumn.sort_order.asc(), StorageKanbanColumn.created_at.asc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def get_column(self, project_id: UUID, column_id: UUID) -> StorageKanbanColumn | None:
        """Fetch a Kanban column by ID inside a project."""
        stmt = select(StorageKanbanColumn).where(
            StorageKanbanColumn.project_id == project_id,
            StorageKanbanColumn.id == column_id,
        )
        return await self.session.scalar(stmt)

    async def get_default_column(self, project_id: UUID) -> StorageKanbanColumn | None:
        """Fetch the default Kanban column (or first ordered column) for a project."""
        stmt = (
            select(StorageKanbanColumn)
            .where(StorageKanbanColumn.project_id == project_id)
            .order_by(StorageKanbanColumn.is_default.desc(), StorageKanbanColumn.sort_order.asc())
        )
        return await self.session.scalar(stmt)

    async def get_column_source_counts(self, project_id: UUID) -> dict[UUID | None, int]:
        """Return count of sources per Kanban column in one query."""
        stmt = (
            select(StorageSource.kanban_column_id, func.count())
            .where(StorageSource.project_id == project_id)
            .group_by(StorageSource.kanban_column_id)
        )
        return {col_id: int(cnt) for col_id, cnt in (await self.session.execute(stmt)).all()}

    async def get_source(
        self,
        project_id: UUID,
        source_id: UUID,
        *,
        with_artifacts: bool = False,
    ) -> StorageSource | None:
        """Fetch a StorageSource by ID inside a project."""
        stmt = select(StorageSource).options(selectinload(StorageSource.tags))
        if with_artifacts:
            stmt = stmt.options(
                selectinload(StorageSource.crawled_files),
                selectinload(StorageSource.extracted_links),
                selectinload(StorageSource.child_sources).selectinload(StorageSource.tags),
            )
        stmt = stmt.where(StorageSource.project_id == project_id, StorageSource.id == source_id)
        return await self.session.scalar(stmt)

    async def get_source_any_project(self, source_id: UUID) -> StorageSource | None:
        """Fetch a StorageSource by UUID regardless of project (caller validates access)."""
        stmt = (
            select(StorageSource)
            .options(selectinload(StorageSource.tags))
            .where(StorageSource.id == source_id)
        )
        return await self.session.scalar(stmt)

    async def list_sources(
        self,
        project_id: UUID,
        *,
        folder_filter: str | None = None,
        column_id: UUID | None = None,
        source_type: str | None = None,
        crawl_status: str | None = None,
        tag_ids: list[UUID] | None = None,
        query: str | None = None,
        sort: str = "uploaded_at",
        order: str = "desc",
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[StorageSource], int]:
        """List filtered, sorted, paginated StorageSources with tags eager-loaded."""
        stmt = (
            select(StorageSource)
            .options(selectinload(StorageSource.tags))
            .where(StorageSource.project_id == project_id)
        )

        if folder_filter == "unfiled":
            stmt = stmt.where(StorageSource.folder_id.is_(None))
        elif folder_filter == "pinned":
            stmt = stmt.where(StorageSource.is_pinned.is_(True))
        elif folder_filter and folder_filter != "all":
            stmt = stmt.where(StorageSource.folder_id == UUID(folder_filter))

        if column_id is not None:
            stmt = stmt.where(StorageSource.kanban_column_id == column_id)
        if source_type:
            stmt = stmt.where(StorageSource.source_type == source_type)
        if crawl_status:
            stmt = stmt.where(StorageSource.crawl_status == crawl_status)
        if tag_ids:
            stmt = stmt.where(
                StorageSource.id.in_(
                    select(StorageSourceTag.source_id).where(StorageSourceTag.tag_id.in_(tag_ids))
                )
            )
        if query and query.strip():
            like = f"%{query.strip().lower()}%"
            stmt = stmt.where(
                func.lower(StorageSource.title).like(like)
                | func.lower(func.coalesce(StorageSource.summary, "")).like(like)
                | func.lower(func.coalesce(StorageSource.url, "")).like(like)
                | func.lower(StorageSource.content_markdown).like(like)
            )

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = int(await self.session.scalar(count_stmt) or 0)

        sort_col = {
            "uploaded_at": StorageSource.uploaded_at,
            "source_published_at": StorageSource.source_published_at,
            "title": StorageSource.title,
            "sort_order": StorageSource.sort_order,
        }.get(sort, StorageSource.uploaded_at)

        order_expr = sort_col.asc() if order == "asc" else sort_col.desc()
        stmt = stmt.order_by(StorageSource.is_pinned.desc(), order_expr).offset(offset).limit(limit)
        items = list((await self.session.scalars(stmt)).all())
        return items, total

    async def get_artifact_counts(
        self, source_ids: list[UUID]
    ) -> tuple[dict[UUID, int], dict[UUID, int], dict[UUID, int]]:
        """Return bulk `(files_counts, links_counts, child_counts)` maps to avoid N+1."""
        if not source_ids:
            return {}, {}, {}

        files_stmt = (
            select(StorageSourceFile.source_id, func.count())
            .where(StorageSourceFile.source_id.in_(source_ids))
            .group_by(StorageSourceFile.source_id)
        )
        links_stmt = (
            select(StorageSourceLink.source_id, func.count())
            .where(StorageSourceLink.source_id.in_(source_ids))
            .group_by(StorageSourceLink.source_id)
        )
        children_stmt = (
            select(StorageSource.parent_source_id, func.count())
            .where(StorageSource.parent_source_id.in_(source_ids))
            .group_by(StorageSource.parent_source_id)
        )

        files_map = {sid: int(cnt) for sid, cnt in (await self.session.execute(files_stmt)).all()}
        links_map = {sid: int(cnt) for sid, cnt in (await self.session.execute(links_stmt)).all()}
        children_map = {
            sid: int(cnt)
            for sid, cnt in (await self.session.execute(children_stmt)).all()
            if sid is not None
        }
        return files_map, links_map, children_map

    async def get_crawled_file(self, source_id: UUID, file_id: UUID) -> StorageSourceFile | None:
        """Fetch a crawled file record attached to a source."""
        stmt = select(StorageSourceFile).where(
            StorageSourceFile.source_id == source_id, StorageSourceFile.id == file_id
        )
        return await self.session.scalar(stmt)

    async def get_extracted_link(self, source_id: UUID, link_id: UUID) -> StorageSourceLink | None:
        """Fetch an extracted hyperlink attached to a source."""
        stmt = select(StorageSourceLink).where(
            StorageSourceLink.source_id == source_id, StorageSourceLink.id == link_id
        )
        return await self.session.scalar(stmt)

    async def list_citing_articles(
        self, source_id: UUID, accessible_project_ids: list[UUID]
    ) -> list[tuple[ArticleLink, Article]]:
        """List accessible articles citing or linking to a storage source."""
        if not accessible_project_ids:
            return []
        stmt = (
            select(ArticleLink, Article)
            .join(Article, Article.id == ArticleLink.source_article_id)
            .where(
                ArticleLink.target_type == "source",
                ArticleLink.target_source_id == source_id,
                Article.project_id.in_(accessible_project_ids),
            )
        )
        rows = (await self.session.execute(stmt)).all()
        return [(row[0], row[1]) for row in rows]
