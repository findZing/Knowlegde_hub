"""Nested folders router shared across `storage`, `articles`, and `boards`."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.routers.deps import get_current_actor
from app.schemas.common import ActorContext
from app.schemas.folder import FolderCreateRequest, FolderResponse, FolderUpdateRequest
from app.services.folder_service import FolderService

router = APIRouter(prefix="/projects/{project_id}/folders", tags=["folders"])


@router.get("", response_model=list[FolderResponse])
async def list_folders(
    project_id: UUID,
    module: Literal["storage", "articles", "boards"] = Query(...),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[FolderResponse]:
    """Return nested folder tree for the requested module."""
    return await FolderService(db).list_tree(actor, project_id, module)


@router.post("", response_model=FolderResponse, status_code=status.HTTP_201_CREATED)
async def create_folder(
    project_id: UUID,
    payload: FolderCreateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> FolderResponse:
    """Create a folder inside `storage`, `articles`, or `boards`."""
    return await FolderService(db).create_folder(actor, project_id, payload)


@router.patch("/{folder_id}", response_model=FolderResponse)
async def update_folder(
    project_id: UUID,
    folder_id: UUID,
    payload: FolderUpdateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> FolderResponse:
    """Rename, recolor, reorder, or move a folder."""
    return await FolderService(db).update_folder(actor, project_id, folder_id, payload)


@router.delete("/{folder_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_folder(
    project_id: UUID,
    folder_id: UUID,
    mode: Literal["move_to_parent", "cascade_items"] = Query(default="move_to_parent"),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a folder using `move_to_parent` (safe default) or `cascade_items`."""
    await FolderService(db).delete_folder(actor, project_id, folder_id, mode=mode)
