"""Projects, members, tags, and Overview endpoints."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.routers.deps import get_current_actor
from app.schemas.common import ActorContext
from app.schemas.project import (
    ProjectCreateRequest,
    ProjectMemberAddRequest,
    ProjectMemberResponse,
    ProjectMemberUpdateRequest,
    ProjectOverviewResponse,
    ProjectResponse,
    ProjectUpdateRequest,
    TagCreateRequest,
    TagResponse,
    TagUpdateRequest,
)
from app.services.project_service import ProjectService

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectResponse])
async def list_projects(
    filter: Literal["all", "owned", "shared", "starred", "archived"] = Query(default="all"),
    q: str | None = Query(default=None),
    sort: Literal["last_opened", "updated", "name"] = Query(default="last_opened"),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[ProjectResponse]:
    """List projects accessible to the authenticated user."""
    return await ProjectService(db).list_projects(actor, filter_mode=filter, query=q, sort=sort)


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    """Create a new project with default Storage Kanban columns."""
    return await ProjectService(db).create_project(actor, payload)


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    """Get project details and update `last_opened_at`."""
    return await ProjectService(db).get_project(actor, project_id)


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: UUID,
    payload: ProjectUpdateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    """Update project metadata or personal star state."""
    return await ProjectService(db).update_project(actor, project_id, payload)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a project (owner only)."""
    await ProjectService(db).delete_project(actor, project_id)


@router.get("/{project_id}/overview", response_model=ProjectOverviewResponse)
async def get_project_overview(
    project_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> ProjectOverviewResponse:
    """Get aggregated data for the Project Overview tab."""
    return await ProjectService(db).get_overview(actor, project_id)


@router.get("/{project_id}/members", response_model=list[ProjectMemberResponse])
async def list_project_members(
    project_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[ProjectMemberResponse]:
    """List human collaborators and AI Agent Bots on a project."""
    return await ProjectService(db).list_members(actor, project_id)


@router.post(
    "/{project_id}/members",
    response_model=ProjectMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_project_member(
    project_id: UUID,
    payload: ProjectMemberAddRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> ProjectMemberResponse:
    """Invite a user or attach an AI Agent Bot to a project."""
    return await ProjectService(db).add_member(actor, project_id, payload)


@router.patch("/{project_id}/members/{member_id}", response_model=ProjectMemberResponse)
async def update_project_member(
    project_id: UUID,
    member_id: UUID,
    payload: ProjectMemberUpdateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> ProjectMemberResponse:
    """Change a human member's role."""
    return await ProjectService(db).update_member_role(actor, project_id, member_id, payload)


@router.delete("/{project_id}/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_project_member(
    project_id: UUID,
    member_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Remove a member or AI Agent Bot from a project."""
    await ProjectService(db).remove_member(actor, project_id, member_id)


@router.get("/{project_id}/tags", response_model=list[TagResponse])
async def list_tags(
    project_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[TagResponse]:
    """List colored tags in a project."""
    return await ProjectService(db).list_tags(actor, project_id)


@router.post("/{project_id}/tags", response_model=TagResponse, status_code=status.HTTP_201_CREATED)
async def create_tag(
    project_id: UUID,
    payload: TagCreateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> TagResponse:
    """Create a colored tag."""
    return await ProjectService(db).create_tag(actor, project_id, payload)


@router.patch("/{project_id}/tags/{tag_id}", response_model=TagResponse)
async def update_tag(
    project_id: UUID,
    tag_id: UUID,
    payload: TagUpdateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> TagResponse:
    """Rename or recolor a tag."""
    return await ProjectService(db).update_tag(actor, project_id, tag_id, payload)


@router.delete("/{project_id}/tags/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tag(
    project_id: UUID,
    tag_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a tag."""
    await ProjectService(db).delete_tag(actor, project_id, tag_id)
