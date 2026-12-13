"""Visual Knowledge Board router."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.routers.deps import get_current_actor
from app.schemas.board import (
    BoardCreateRequest,
    BoardDetailResponse,
    BoardEdgeCreateRequest,
    BoardEdgeResponse,
    BoardEdgeUpdateRequest,
    BoardNodesAddRequest,
    BoardNodesBatchUpdateRequest,
    BoardSummaryResponse,
    BoardUpdateRequest,
)
from app.schemas.common import ActorContext
from app.services.board_service import BoardService

router = APIRouter(prefix="/projects/{project_id}/boards", tags=["boards"])


@router.get("", response_model=list[BoardSummaryResponse])
async def list_boards(
    project_id: UUID,
    folder_id: str | None = Query(default=None),
    q: str | None = Query(default=None),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[BoardSummaryResponse]:
    """List Visual Boards in a project."""
    return await BoardService(db).list_boards(actor, project_id, folder_filter=folder_id, query=q)


@router.post("", response_model=BoardDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_board(
    project_id: UUID,
    payload: BoardCreateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> BoardDetailResponse:
    """Create a new Visual Board."""
    return await BoardService(db).create_board(actor, project_id, payload)


@router.get("/{board_id}", response_model=BoardDetailResponse)
async def get_board(
    project_id: UUID,
    board_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> BoardDetailResponse:
    """Fetch complete Board state including nodes, computed auto-edges, and manual edges."""
    return await BoardService(db).get_board_detail(actor, project_id, board_id)


@router.patch("/{board_id}", response_model=BoardDetailResponse)
async def update_board(
    project_id: UUID,
    board_id: UUID,
    payload: BoardUpdateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> BoardDetailResponse:
    """Update Board metadata, folder, or viewport."""
    return await BoardService(db).update_board(actor, project_id, board_id, payload)


@router.delete("/{board_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_board(
    project_id: UUID,
    board_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a Visual Board."""
    await BoardService(db).delete_board(actor, project_id, board_id)


@router.post(
    "/{board_id}/nodes", response_model=BoardDetailResponse, status_code=status.HTTP_201_CREATED
)
async def add_board_nodes(
    project_id: UUID,
    board_id: UUID,
    payload: BoardNodesAddRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> BoardDetailResponse:
    """Add Article, Storage Source, Sticky Note, or Group nodes onto a Board."""
    return await BoardService(db).add_nodes(actor, project_id, board_id, payload)


@router.patch("/{board_id}/nodes/batch", response_model=BoardDetailResponse)
async def batch_update_board_nodes(
    project_id: UUID,
    board_id: UUID,
    payload: BoardNodesBatchUpdateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> BoardDetailResponse:
    """Batch update node positions, sizes, colors, or parent groups."""
    return await BoardService(db).batch_update_nodes(actor, project_id, board_id, payload)


@router.delete("/{board_id}/nodes/{node_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_board_node(
    project_id: UUID,
    board_id: UUID,
    node_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Remove a node from the Board without deleting original Articles or Sources."""
    await BoardService(db).remove_node(actor, project_id, board_id, node_id)


@router.post(
    "/{board_id}/edges", response_model=BoardEdgeResponse, status_code=status.HTTP_201_CREATED
)
async def create_manual_edge(
    project_id: UUID,
    board_id: UUID,
    payload: BoardEdgeCreateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> BoardEdgeResponse:
    """Create a manual edge with optional label and Markdown note."""
    return await BoardService(db).create_manual_edge(actor, project_id, board_id, payload)


@router.patch("/{board_id}/edges/{edge_id}", response_model=BoardEdgeResponse)
async def update_board_edge(
    project_id: UUID,
    board_id: UUID,
    edge_id: str,
    payload: BoardEdgeUpdateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> BoardEdgeResponse:
    """Update a manual edge or create/update an auto-edge override (`auto:<src>:<tgt>`)."""
    return await BoardService(db).upsert_or_update_edge(
        actor, project_id, board_id, edge_id, payload
    )


@router.delete("/{board_id}/edges/{edge_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_board_edge(
    project_id: UUID,
    board_id: UUID,
    edge_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a manual edge or reset an auto-edge override."""
    await BoardService(db).delete_edge(actor, project_id, board_id, edge_id)
