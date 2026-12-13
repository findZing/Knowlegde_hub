"""Nested folder repository for `storage`, `articles`, and `boards`."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.article import Article
from app.models.board import Board
from app.models.project import Folder
from app.models.storage import StorageSource


class FolderRepository:
    """Data-access methods for hierarchical folders and item counts."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, project_id: UUID, folder_id: UUID) -> Folder | None:
        """Fetch a folder inside a specific project."""
        stmt = select(Folder).where(Folder.project_id == project_id, Folder.id == folder_id)
        return await self.session.scalar(stmt)

    async def list_by_module(self, project_id: UUID, module: str) -> list[Folder]:
        """List all folders for a module ordered by `sort_order` and name."""
        stmt = (
            select(Folder)
            .where(Folder.project_id == project_id, Folder.module == module)
            .order_by(Folder.sort_order.asc(), Folder.name.asc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def get_item_counts(self, project_id: UUID, module: str) -> dict[UUID | None, int]:
        """Return mapping of `folder_id -> item_count` in one aggregate query."""
        if module == "storage":
            stmt = (
                select(StorageSource.folder_id, func.count())
                .where(StorageSource.project_id == project_id)
                .group_by(StorageSource.folder_id)
            )
        elif module == "articles":
            stmt = (
                select(Article.folder_id, func.count())
                .where(Article.project_id == project_id)
                .group_by(Article.folder_id)
            )
        else:
            stmt = (
                select(Board.folder_id, func.count())
                .where(Board.project_id == project_id)
                .group_by(Board.folder_id)
            )
        rows = (await self.session.execute(stmt)).all()
        return {folder_id: int(count) for folder_id, count in rows}
