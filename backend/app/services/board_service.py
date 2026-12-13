"""Visual Knowledge Board service: nodes, computed auto-edges, manual edges & edge notes."""

from typing import Literal, cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationError
from app.core.security import validate_color_value
from app.models.article import Article
from app.models.board import Board, BoardEdge, BoardNode
from app.models.storage import StorageSource
from app.repositories.board_repo import BoardRepository
from app.repositories.folder_repo import FolderRepository
from app.repositories.project_repo import ProjectRepository
from app.schemas.board import (
    BoardCreateRequest,
    BoardDetailResponse,
    BoardEdgeCreateRequest,
    BoardEdgeResponse,
    BoardEdgeUpdateRequest,
    BoardNodeResponse,
    BoardNodesAddRequest,
    BoardNodesBatchUpdateRequest,
    BoardSummaryResponse,
    BoardUpdateRequest,
)
from app.schemas.common import ActorContext
from app.services.project_service import ProjectService, actor_to_summary
from app.services.sse_bus import get_sse_bus


class BoardService:
    """Manage Visual Boards, selective nodes, auto-edges, manual edges, and edge notes."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = BoardRepository(session)
        self.folder_repo = FolderRepository(session)
        self.project_repo = ProjectRepository(session)
        self.project_svc = ProjectService(session)

    def _to_summary(self, board: Board, nodes_count: int = 0) -> BoardSummaryResponse:
        """Map Board ORM entity to summary DTO."""
        return BoardSummaryResponse(
            id=board.id,
            project_id=board.project_id,
            folder_id=board.folder_id,
            name=board.name,
            description=board.description,
            color=board.color,
            is_pinned=board.is_pinned,
            sort_order=board.sort_order,
            nodes_count=nodes_count,
            created_at=board.created_at,
            updated_at=board.updated_at,
        )

    async def list_boards(
        self,
        actor: ActorContext,
        project_id: UUID,
        *,
        folder_filter: str | None = None,
        query: str | None = None,
    ) -> list[BoardSummaryResponse]:
        """List Visual Boards in a project with folder/search filtering."""
        await self.project_svc.require_access(actor, project_id, min_role="viewer")
        boards = await self.repo.list_boards(project_id, folder_filter=folder_filter, query=query)
        counts = await self.repo.get_node_counts([b.id for b in boards])
        return [self._to_summary(b, counts.get(b.id, 0)) for b in boards]

    async def create_board(
        self, actor: ActorContext, project_id: UUID, payload: BoardCreateRequest
    ) -> BoardDetailResponse:
        """Create a new Visual Board inside a project folder."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        if payload.folder_id is not None:
            folder = await self.folder_repo.get_by_id(project_id, payload.folder_id)
            if folder is None or folder.module != "boards":
                raise NotFoundError("Board folder not found.")

        board = Board(
            project_id=project_id,
            folder_id=payload.folder_id,
            name=payload.name.strip(),
            description=payload.description,
            color=validate_color_value(payload.color),
            created_by_user_id=actor.user_id,
            created_by_bot_id=actor.bot_id,
        )
        self.session.add(board)
        await self.session.flush()
        await self.project_svc.record_activity(
            project_id=project_id,
            actor=actor,
            action="board.created",
            entity_type="board",
            entity_id=board.id,
            entity_title=board.name,
        )
        await self.session.commit()

        await get_sse_bus().publish(
            project_id=project_id,
            event_name="board.changed",
            entity_type="board",
            entity_id=board.id,
            actor=actor_to_summary(actor),
        )
        return await self.get_board_detail(actor, project_id, board.id)

    async def get_board_detail(
        self, actor: ActorContext, project_id: UUID, board_id: UUID
    ) -> BoardDetailResponse:
        """Return full Board state: resolved nodes + computed `auto_edges` + `manual_edges`."""
        await self.project_svc.require_access(actor, project_id, min_role="viewer")
        board = await self.repo.get_board(project_id, board_id, with_elements=True)
        if board is None:
            raise NotFoundError("Board not found.")

        accessible_pids = set(await self.project_repo.list_accessible_project_ids(actor))
        article_ids = [n.article_id for n in board.nodes if n.article_id is not None]
        source_ids = [n.source_id for n in board.nodes if n.source_id is not None]

        articles_map: dict[UUID, Article] = {}
        if article_ids:
            for a in (
                await self.session.scalars(select(Article).where(Article.id.in_(article_ids)))
            ).all():
                articles_map[a.id] = a

        sources_map: dict[UUID, StorageSource] = {}
        if source_ids:
            for s in (
                await self.session.scalars(
                    select(StorageSource).where(StorageSource.id.in_(source_ids))
                )
            ).all():
                sources_map[s.id] = s

        node_responses: list[BoardNodeResponse] = []
        article_to_node_ids: dict[UUID, list[UUID]] = {}
        source_to_node_ids: dict[UUID, list[UUID]] = {}

        for n in board.nodes:
            ref_status: Literal["valid", "broken", "restricted"] | None = None
            ref_project_id: UUID | None = None
            is_cross = False
            title = n.title
            summary: str | None = None
            source_type: str | None = None
            source_published_at = None
            color = n.color

            if n.node_type == "article":
                if n.article_id is None or n.article_id not in articles_map:
                    ref_status = "broken"
                    title = title or "Deleted Article"
                else:
                    art = articles_map[n.article_id]
                    ref_project_id = art.project_id
                    is_cross = art.project_id != project_id
                    if art.project_id in accessible_pids:
                        ref_status = "valid"
                        title = art.title
                        summary = art.summary
                        color = color or art.color
                        article_to_node_ids.setdefault(art.id, []).append(n.id)
                    else:
                        ref_status = "restricted"
                        title = "Restricted Article"
            elif n.node_type == "source":
                if n.source_id is None or n.source_id not in sources_map:
                    ref_status = "broken"
                    title = title or "Deleted Source"
                else:
                    src = sources_map[n.source_id]
                    ref_project_id = src.project_id
                    is_cross = src.project_id != project_id
                    if src.project_id in accessible_pids:
                        ref_status = "valid"
                        title = src.title
                        summary = src.summary
                        source_type = src.source_type
                        source_published_at = src.source_published_at
                        color = color or src.color
                        source_to_node_ids.setdefault(src.id, []).append(n.id)
                    else:
                        ref_status = "restricted"
                        title = "Restricted Source"

            node_type_lit: Literal["article", "source", "sticky_note", "group"] = (
                cast(Literal["article", "source", "sticky_note", "group"], n.node_type)
                if n.node_type in ("article", "source", "sticky_note", "group")
                else "sticky_note"
            )
            node_responses.append(
                BoardNodeResponse(
                    id=n.id,
                    board_id=n.board_id,
                    node_type=node_type_lit,
                    article_id=n.article_id,
                    source_id=n.source_id,
                    raw_ref_id=n.raw_ref_id,
                    ref_status=ref_status,
                    ref_project_id=ref_project_id if ref_status == "valid" else None,
                    is_cross_project=is_cross,
                    parent_group_id=n.parent_group_id,
                    title=title,
                    summary=summary,
                    content_markdown=n.content_markdown,
                    source_type=source_type,
                    source_published_at=source_published_at,
                    color=color,
                    pos_x=n.pos_x,
                    pos_y=n.pos_y,
                    width=n.width,
                    height=n.height,
                    z_index=n.z_index,
                    style_json=n.style_json,
                    created_at=n.created_at,
                    updated_at=n.updated_at,
                )
            )

        overrides_by_pair: dict[tuple[UUID, UUID], BoardEdge] = {}
        manual_edges: list[BoardEdgeResponse] = []
        for edge in board.edges:
            if edge.edge_kind == "auto_override":
                overrides_by_pair[(edge.source_node_id, edge.target_node_id)] = edge
            else:
                manual_edges.append(
                    BoardEdgeResponse(
                        id=str(edge.id),
                        persisted_edge_id=edge.id,
                        board_id=board.id,
                        source_node_id=edge.source_node_id,
                        target_node_id=edge.target_node_id,
                        edge_kind="manual",
                        label=edge.label,
                        note_markdown=edge.note_markdown,
                        color=edge.color,
                        line_style=edge.line_style,  # type: ignore[arg-type]
                        arrow_type=edge.arrow_type,  # type: ignore[arg-type]
                        is_hidden=edge.is_hidden,
                    )
                )

        # Compute Auto-Edges from ArticleLink rows connecting nodes present on this Board
        present_links = await self.repo.get_links_between_articles(
            list(article_to_node_ids.keys()), list(source_to_node_ids.keys())
        )
        auto_edges: list[BoardEdgeResponse] = []
        seen_auto_pairs: set[tuple[UUID, UUID]] = set()

        for lnk in present_links:
            src_nodes = article_to_node_ids.get(lnk.source_article_id, [])
            tgt_nodes = (
                article_to_node_ids.get(lnk.target_article_id, [])
                if lnk.target_type == "article" and lnk.target_article_id
                else source_to_node_ids.get(lnk.target_source_id, [])
                if lnk.target_source_id
                else []
            )
            for sn_id in src_nodes:
                for tn_id in tgt_nodes:
                    if sn_id == tn_id or (sn_id, tn_id) in seen_auto_pairs:
                        continue
                    seen_auto_pairs.add((sn_id, tn_id))
                    ov = overrides_by_pair.get((sn_id, tn_id))
                    auto_edges.append(
                        BoardEdgeResponse(
                            id=f"auto:{sn_id}:{tn_id}",
                            persisted_edge_id=ov.id if ov else None,
                            board_id=board.id,
                            source_node_id=sn_id,
                            target_node_id=tn_id,
                            edge_kind="auto",
                            link_kind=("footnote" if lnk.link_kind == "footnote" else "wikilink"),
                            label=(
                                ov.label
                                if ov and ov.label is not None
                                else (
                                    f"Cites [^{lnk.footnote_key}]"
                                    if lnk.link_kind == "footnote" and lnk.footnote_key
                                    else "[[Link]]"
                                )
                            ),
                            note_markdown=ov.note_markdown if ov else None,
                            color=ov.color if ov else None,
                            line_style=ov.line_style if ov else "solid",  # type: ignore[arg-type]
                            arrow_type=ov.arrow_type if ov else "end",  # type: ignore[arg-type]
                            is_hidden=ov.is_hidden if ov else False,
                        )
                    )

        summary_dto = self._to_summary(board, len(node_responses))
        return BoardDetailResponse(
            **summary_dto.model_dump(),
            viewport_json=board.viewport_json,
            nodes=node_responses,
            auto_edges=auto_edges,
            manual_edges=manual_edges,
        )

    async def update_board(
        self, actor: ActorContext, project_id: UUID, board_id: UUID, payload: BoardUpdateRequest
    ) -> BoardDetailResponse:
        """Update Board metadata, folder, or saved pan/zoom viewport."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        board = await self.repo.get_board(project_id, board_id)
        if board is None:
            raise NotFoundError("Board not found.")

        if payload.name is not None:
            board.name = payload.name.strip()
        if payload.clear_folder:
            board.folder_id = None
        elif payload.folder_id is not None:
            folder = await self.folder_repo.get_by_id(project_id, payload.folder_id)
            if folder is None or folder.module != "boards":
                raise NotFoundError("Board folder not found.")
            board.folder_id = folder.id
        if payload.description is not None:
            board.description = payload.description
        if payload.color is not None:
            board.color = validate_color_value(payload.color)
        if payload.viewport_json is not None:
            board.viewport_json = payload.viewport_json
        if payload.is_pinned is not None:
            board.is_pinned = payload.is_pinned
        if payload.sort_order is not None:
            board.sort_order = payload.sort_order

        await self.session.commit()
        await get_sse_bus().publish(
            project_id=project_id,
            event_name="board.changed",
            entity_type="board",
            entity_id=board.id,
            actor=actor_to_summary(actor),
        )
        return await self.get_board_detail(actor, project_id, board.id)

    async def delete_board(self, actor: ActorContext, project_id: UUID, board_id: UUID) -> None:
        """Delete a Visual Board without affecting original articles or sources."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        board = await self.repo.get_board(project_id, board_id)
        if board is None:
            raise NotFoundError("Board not found.")
        await self.project_svc.record_activity(
            project_id=project_id,
            actor=actor,
            action="board.deleted",
            entity_type="board",
            entity_id=board.id,
            entity_title=board.name,
        )
        await self.session.delete(board)
        await self.session.commit()
        await get_sse_bus().publish(
            project_id=project_id,
            event_name="board.changed",
            entity_type="board",
            entity_id=board_id,
            actor=actor_to_summary(actor),
        )

    async def add_nodes(
        self, actor: ActorContext, project_id: UUID, board_id: UUID, payload: BoardNodesAddRequest
    ) -> BoardDetailResponse:
        """Add Article, Storage Source, Sticky Note, or Group nodes onto a Board."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        board = await self.repo.get_board(project_id, board_id)
        if board is None:
            raise NotFoundError("Board not found.")

        accessible_pids = set(await self.project_repo.list_accessible_project_ids(actor))

        for item in payload.nodes:
            raw_ref_id: UUID | None = None
            if item.node_type == "article":
                if item.article_id is None:
                    raise ValidationError("article_id is required for node_type='article'.")
                art = await self.session.get(Article, item.article_id)
                if art is None or art.project_id not in accessible_pids:
                    raise NotFoundError("Referenced article not found or inaccessible.")
                raw_ref_id = art.id
            elif item.node_type == "source":
                if item.source_id is None:
                    raise ValidationError("source_id is required for node_type='source'.")
                src = await self.session.get(StorageSource, item.source_id)
                if src is None or src.project_id not in accessible_pids:
                    raise NotFoundError("Referenced storage source not found or inaccessible.")
                raw_ref_id = src.id

            if item.parent_group_id is not None:
                grp = await self.repo.get_node(board_id, item.parent_group_id)
                if grp is None or grp.node_type != "group":
                    raise NotFoundError("Parent group node not found on this board.")

            node = BoardNode(
                board_id=board.id,
                node_type=item.node_type,
                article_id=item.article_id,
                source_id=item.source_id,
                raw_ref_id=raw_ref_id,
                parent_group_id=item.parent_group_id,
                title=item.title,
                content_markdown=item.content_markdown,
                color=validate_color_value(item.color),
                pos_x=item.pos_x,
                pos_y=item.pos_y,
                width=item.width,
                height=item.height,
                z_index=item.z_index,
                style_json=item.style_json,
            )
            self.session.add(node)

        await self.project_svc.record_activity(
            project_id=project_id,
            actor=actor,
            action="board.nodes_added",
            entity_type="board",
            entity_id=board.id,
            entity_title=board.name,
            metadata={"added_count": len(payload.nodes)},
        )
        await self.session.commit()
        await get_sse_bus().publish(
            project_id=project_id,
            event_name="board.changed",
            entity_type="board",
            entity_id=board.id,
            actor=actor_to_summary(actor),
        )
        return await self.get_board_detail(actor, project_id, board.id)

    async def batch_update_nodes(
        self,
        actor: ActorContext,
        project_id: UUID,
        board_id: UUID,
        payload: BoardNodesBatchUpdateRequest,
    ) -> BoardDetailResponse:
        """Persist position, size, color, content, or group updates across multiple nodes."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        board = await self.repo.get_board(project_id, board_id)
        if board is None:
            raise NotFoundError("Board not found.")

        for item in payload.nodes:
            node = await self.repo.get_node(board_id, item.id)
            if node is None:
                raise NotFoundError(f"Board node '{item.id}' not found.")
            if item.clear_parent_group:
                node.parent_group_id = None
            elif item.parent_group_id is not None:
                if item.parent_group_id == node.id:
                    raise ValidationError("A group node cannot contain itself.")
                node.parent_group_id = item.parent_group_id
            if item.title is not None:
                node.title = item.title
            if item.content_markdown is not None:
                node.content_markdown = item.content_markdown
            if item.color is not None:
                node.color = validate_color_value(item.color)
            if item.pos_x is not None:
                node.pos_x = item.pos_x
            if item.pos_y is not None:
                node.pos_y = item.pos_y
            if item.width is not None:
                node.width = item.width
            if item.height is not None:
                node.height = item.height
            if item.z_index is not None:
                node.z_index = item.z_index
            if item.style_json is not None:
                node.style_json = item.style_json

        await self.session.commit()
        await get_sse_bus().publish(
            project_id=project_id,
            event_name="board.changed",
            entity_type="board",
            entity_id=board.id,
            actor=actor_to_summary(actor),
        )
        return await self.get_board_detail(actor, project_id, board.id)

    async def remove_node(
        self, actor: ActorContext, project_id: UUID, board_id: UUID, node_id: UUID
    ) -> None:
        """Remove a node from a Board WITHOUT deleting the underlying Article or Source."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        board = await self.repo.get_board(project_id, board_id)
        if board is None:
            raise NotFoundError("Board not found.")
        node = await self.repo.get_node(board_id, node_id)
        if node is None:
            raise NotFoundError("Board node not found.")

        await self.session.delete(node)
        await self.session.commit()
        await get_sse_bus().publish(
            project_id=project_id,
            event_name="board.changed",
            entity_type="board",
            entity_id=board.id,
            actor=actor_to_summary(actor),
        )

    async def create_manual_edge(
        self,
        actor: ActorContext,
        project_id: UUID,
        board_id: UUID,
        payload: BoardEdgeCreateRequest,
    ) -> BoardEdgeResponse:
        """Create a board-scoped Manual-Edge with optional label and Markdown note."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        board = await self.repo.get_board(project_id, board_id)
        if board is None:
            raise NotFoundError("Board not found.")
        if payload.source_node_id == payload.target_node_id:
            raise ValidationError("Cannot connect a node to itself.")
        src_node = await self.repo.get_node(board_id, payload.source_node_id)
        tgt_node = await self.repo.get_node(board_id, payload.target_node_id)
        if src_node is None or tgt_node is None:
            raise NotFoundError("Source or target board node not found.")

        edge = BoardEdge(
            board_id=board.id,
            source_node_id=src_node.id,
            target_node_id=tgt_node.id,
            edge_kind="manual",
            label=payload.label,
            note_markdown=payload.note_markdown,
            color=validate_color_value(payload.color),
            line_style=payload.line_style,
            arrow_type=payload.arrow_type,
            created_by_user_id=actor.user_id,
            created_by_bot_id=actor.bot_id,
        )
        self.session.add(edge)
        await self.project_svc.record_activity(
            project_id=project_id,
            actor=actor,
            action="board.edge_created",
            entity_type="board",
            entity_id=board.id,
            entity_title=board.name,
            metadata={"label": payload.label},
        )
        await self.session.commit()
        await self.session.refresh(edge)

        await get_sse_bus().publish(
            project_id=project_id,
            event_name="board.changed",
            entity_type="board",
            entity_id=board.id,
            actor=actor_to_summary(actor),
        )
        return BoardEdgeResponse(
            id=str(edge.id),
            persisted_edge_id=edge.id,
            board_id=edge.board_id,
            source_node_id=edge.source_node_id,
            target_node_id=edge.target_node_id,
            edge_kind="manual",
            label=edge.label,
            note_markdown=edge.note_markdown,
            color=edge.color,
            line_style=edge.line_style,  # type: ignore[arg-type]
            arrow_type=edge.arrow_type,  # type: ignore[arg-type]
            is_hidden=edge.is_hidden,
        )

    async def upsert_or_update_edge(
        self,
        actor: ActorContext,
        project_id: UUID,
        board_id: UUID,
        edge_id_or_auto: str,
        payload: BoardEdgeUpdateRequest,
    ) -> BoardEdgeResponse:
        """Update an existing manual edge or create/update an override on an auto-edge."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        board = await self.repo.get_board(project_id, board_id)
        if board is None:
            raise NotFoundError("Board not found.")

        edge: BoardEdge | None = None
        if edge_id_or_auto.startswith("auto:") or payload.edge_kind == "auto_override":
            if edge_id_or_auto.startswith("auto:"):
                parts = edge_id_or_auto.split(":")
                if len(parts) != 3:
                    raise ValidationError("Invalid auto-edge identifier.")
                sn_id, tn_id = UUID(parts[1]), UUID(parts[2])
            else:
                if payload.source_node_id is None or payload.target_node_id is None:
                    raise ValidationError(
                        "source_node_id and target_node_id are required for auto_override."
                    )
                sn_id, tn_id = payload.source_node_id, payload.target_node_id

            edge = await self.repo.get_auto_override(board_id, sn_id, tn_id)
            if edge is None:
                if (await self.repo.get_node(board_id, sn_id)) is None or (
                    await self.repo.get_node(board_id, tn_id)
                ) is None:
                    raise NotFoundError("Source or target board node not found.")
                edge = BoardEdge(
                    board_id=board_id,
                    source_node_id=sn_id,
                    target_node_id=tn_id,
                    edge_kind="auto_override",
                    line_style="solid",
                    arrow_type="end",
                    created_by_user_id=actor.user_id,
                    created_by_bot_id=actor.bot_id,
                )
                self.session.add(edge)
        else:
            edge = await self.repo.get_edge(board_id, UUID(edge_id_or_auto))
            if edge is None:
                raise NotFoundError("Board edge not found.")

        if payload.label is not None:
            edge.label = payload.label
        if payload.note_markdown is not None:
            edge.note_markdown = payload.note_markdown
        if payload.color is not None:
            edge.color = validate_color_value(payload.color)
        if payload.line_style is not None:
            edge.line_style = payload.line_style
        if payload.arrow_type is not None:
            edge.arrow_type = payload.arrow_type
        if payload.is_hidden is not None:
            edge.is_hidden = payload.is_hidden

        await self.session.commit()
        await self.session.refresh(edge)

        await get_sse_bus().publish(
            project_id=project_id,
            event_name="board.changed",
            entity_type="board",
            entity_id=board.id,
            actor=actor_to_summary(actor),
        )
        return BoardEdgeResponse(
            id=f"auto:{edge.source_node_id}:{edge.target_node_id}"
            if edge.edge_kind == "auto_override"
            else str(edge.id),
            persisted_edge_id=edge.id,
            board_id=edge.board_id,
            source_node_id=edge.source_node_id,
            target_node_id=edge.target_node_id,
            edge_kind="auto" if edge.edge_kind == "auto_override" else "manual",
            label=edge.label,
            note_markdown=edge.note_markdown,
            color=edge.color,
            line_style=edge.line_style,  # type: ignore[arg-type]
            arrow_type=edge.arrow_type,  # type: ignore[arg-type]
            is_hidden=edge.is_hidden,
        )

    async def delete_edge(
        self, actor: ActorContext, project_id: UUID, board_id: UUID, edge_id: UUID
    ) -> None:
        """Delete a manual edge or reset an auto-edge override back to defaults."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        board = await self.repo.get_board(project_id, board_id)
        if board is None:
            raise NotFoundError("Board not found.")
        edge = await self.repo.get_edge(board_id, edge_id)
        if edge is None:
            raise NotFoundError("Board edge not found.")
        await self.session.delete(edge)
        await self.session.commit()
        await get_sse_bus().publish(
            project_id=project_id,
            event_name="board.changed",
            entity_type="board",
            entity_id=board.id,
            actor=actor_to_summary(actor),
        )
