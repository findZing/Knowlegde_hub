"""Visual Board, node, and edge repository."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.article import ArticleLink
from app.models.board import Board, BoardEdge, BoardNode


class BoardRepository:
    """Data-access methods for Visual Boards, nodes, and edges."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_boards(
        self,
        project_id: UUID,
        *,
        folder_filter: str | None = None,
        query: str | None = None,
    ) -> list[Board]:
        """List Visual Boards in a project with optional folder and search filters."""
        stmt = select(Board).where(Board.project_id == project_id)
        if folder_filter == "unfiled":
            stmt = stmt.where(Board.folder_id.is_(None))
        elif folder_filter == "pinned":
            stmt = stmt.where(Board.is_pinned.is_(True))
        elif folder_filter and folder_filter != "all":
            stmt = stmt.where(Board.folder_id == UUID(folder_filter))
        if query and query.strip():
            like = f"%{query.strip().lower()}%"
            stmt = stmt.where(
                func.lower(Board.name).like(like)
                | func.lower(func.coalesce(Board.description, "")).like(like)
            )
        stmt = stmt.order_by(
            Board.is_pinned.desc(), Board.sort_order.asc(), Board.updated_at.desc()
        )
        return list((await self.session.scalars(stmt)).all())

    async def get_node_counts(self, board_ids: list[UUID]) -> dict[UUID, int]:
        """Return node count per board in one aggregate query."""
        if not board_ids:
            return {}
        stmt = (
            select(BoardNode.board_id, func.count())
            .where(BoardNode.board_id.in_(board_ids))
            .group_by(BoardNode.board_id)
        )
        return {bid: int(cnt) for bid, cnt in (await self.session.execute(stmt)).all()}

    async def get_board(
        self, project_id: UUID, board_id: UUID, *, with_elements: bool = False
    ) -> Board | None:
        """Fetch a Board inside a project, optionally eager-loading nodes and edges."""
        stmt = select(Board)
        if with_elements:
            stmt = stmt.options(selectinload(Board.nodes), selectinload(Board.edges))
        stmt = stmt.where(Board.project_id == project_id, Board.id == board_id)
        return await self.session.scalar(stmt)

    async def get_node(self, board_id: UUID, node_id: UUID) -> BoardNode | None:
        """Fetch a BoardNode belonging to a board."""
        stmt = select(BoardNode).where(BoardNode.board_id == board_id, BoardNode.id == node_id)
        return await self.session.scalar(stmt)

    async def get_edge(self, board_id: UUID, edge_id: UUID) -> BoardEdge | None:
        """Fetch a persisted BoardEdge belonging to a board."""
        stmt = select(BoardEdge).where(BoardEdge.board_id == board_id, BoardEdge.id == edge_id)
        return await self.session.scalar(stmt)

    async def get_auto_override(
        self, board_id: UUID, source_node_id: UUID, target_node_id: UUID
    ) -> BoardEdge | None:
        """Fetch an existing `auto_override` edge record for a node pair."""
        stmt = select(BoardEdge).where(
            BoardEdge.board_id == board_id,
            BoardEdge.edge_kind == "auto_override",
            BoardEdge.source_node_id == source_node_id,
            BoardEdge.target_node_id == target_node_id,
        )
        return await self.session.scalar(stmt)

    async def get_links_between_articles(
        self, article_ids: list[UUID], source_ids: list[UUID]
    ) -> list[ArticleLink]:
        """Fetch ArticleLink rows connecting any present Board nodes."""
        if not article_ids:
            return []
        stmt = select(ArticleLink).where(ArticleLink.source_article_id.in_(article_ids))
        links = list((await self.session.scalars(stmt)).all())
        article_set = set(article_ids)
        source_set = set(source_ids)
        return [
            lnk
            for lnk in links
            if (lnk.target_type == "article" and lnk.target_article_id in article_set)
            or (lnk.target_type == "source" and lnk.target_source_id in source_set)
        ]
