"""Articles, link graph, revision history, and media endpoints."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.routers.deps import get_current_actor
from app.schemas.article import (
    ArticleCreateRequest,
    ArticleDetailResponse,
    ArticleRevisionDetailResponse,
    ArticleRevisionResponse,
    ArticleSummaryResponse,
    ArticleUpdateRequest,
    MediaAssetResponse,
)
from app.schemas.common import ActorContext, PaginatedResponse
from app.schemas.project import GraphPayloadResponse
from app.services.article_service import ArticleService

router = APIRouter(tags=["articles"])


@router.get(
    "/projects/{project_id}/articles", response_model=PaginatedResponse[ArticleSummaryResponse]
)
async def list_articles(
    project_id: UUID,
    folder_id: str | None = Query(default=None),
    tag_ids: list[UUID] | None = Query(default=None),
    q: str | None = Query(default=None),
    pinned_only: bool = Query(default=False),
    sort: Literal["updated_at", "created_at", "title"] = Query(default="updated_at"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ArticleSummaryResponse]:
    """List articles in a project."""
    return await ArticleService(db).list_articles(
        actor,
        project_id,
        folder_filter=folder_id,
        tag_ids=tag_ids,
        query=q,
        pinned_only=pinned_only,
        sort=sort,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/projects/{project_id}/articles",
    response_model=ArticleDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_article(
    project_id: UUID,
    payload: ArticleCreateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> ArticleDetailResponse:
    """Create a Markdown article and initialize links + revision v1."""
    return await ArticleService(db).create_article(actor, project_id, payload)


@router.get("/projects/{project_id}/articles/{article_id}", response_model=ArticleDetailResponse)
async def get_article(
    project_id: UUID,
    article_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> ArticleDetailResponse:
    """Fetch an article with resolved links, backlinks, and footnotes."""
    return await ArticleService(db).get_article(actor, project_id, article_id)


@router.patch("/projects/{project_id}/articles/{article_id}", response_model=ArticleDetailResponse)
async def update_article(
    project_id: UUID,
    article_id: UUID,
    payload: ArticleUpdateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> ArticleDetailResponse:
    """Update an article, rebuild links, and optionally create a revision snapshot."""
    return await ArticleService(db).update_article(actor, project_id, article_id, payload)


@router.delete(
    "/projects/{project_id}/articles/{article_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_article(
    project_id: UUID,
    article_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete an article."""
    await ArticleService(db).delete_article(actor, project_id, article_id)


@router.get(
    "/projects/{project_id}/articles/{article_id}/graph", response_model=GraphPayloadResponse
)
async def get_article_local_graph(
    project_id: UUID,
    article_id: UUID,
    depth: int = Query(default=1, ge=1, le=3),
    include_sources: bool = Query(default=True),
    include_cross_project: bool = Query(default=True),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> GraphPayloadResponse:
    """Return Obsidian-style Local Link Graph around an article."""
    return await ArticleService(db).get_local_graph(
        actor,
        project_id,
        article_id,
        depth=depth,
        include_sources=include_sources,
        include_cross_project=include_cross_project,
    )


@router.get("/projects/{project_id}/graph", response_model=GraphPayloadResponse)
async def get_project_global_graph(
    project_id: UUID,
    include_sources: bool = Query(default=True),
    include_cross_project: bool = Query(default=True),
    folder_id: UUID | None = Query(default=None),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> GraphPayloadResponse:
    """Return Global Knowledge Graph for a project."""
    return await ArticleService(db).get_global_graph(
        actor,
        project_id,
        include_sources=include_sources,
        include_cross_project=include_cross_project,
        folder_id=folder_id,
    )


@router.get(
    "/projects/{project_id}/articles/{article_id}/revisions",
    response_model=list[ArticleRevisionResponse],
)
async def list_article_revisions(
    project_id: UUID,
    article_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[ArticleRevisionResponse]:
    """List article revision history."""
    return await ArticleService(db).list_revisions(actor, project_id, article_id)


@router.get(
    "/projects/{project_id}/articles/{article_id}/revisions/{version}",
    response_model=ArticleRevisionDetailResponse,
)
async def get_article_revision(
    project_id: UUID,
    article_id: UUID,
    version: int,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> ArticleRevisionDetailResponse:
    """Read a specific article revision snapshot."""
    return await ArticleService(db).get_revision(actor, project_id, article_id, version)


@router.post(
    "/projects/{project_id}/articles/{article_id}/revisions/{version}/restore",
    response_model=ArticleDetailResponse,
)
async def restore_article_revision(
    project_id: UUID,
    article_id: UUID,
    version: int,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> ArticleDetailResponse:
    """Restore an article to a previous revision snapshot."""
    return await ArticleService(db).restore_revision(actor, project_id, article_id, version)


@router.post(
    "/projects/{project_id}/media",
    response_model=MediaAssetResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_media(
    project_id: UUID,
    file: UploadFile = File(...),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> MediaAssetResponse:
    """Upload an image for Markdown Editor or Visual Board Sticky Notes."""
    content = await file.read()
    return await ArticleService(db).upload_media(
        actor,
        project_id,
        file_name=file.filename or "image.png",
        mime_type=file.content_type or "image/png",
        content=content,
    )


@router.get("/media/{asset_id}")
async def get_media(
    asset_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Serve uploaded image bytes after enforcing read access on the owning project."""
    data, filename, mime = await ArticleService(db).get_media_bytes(actor, asset_id)
    return Response(
        content=data,
        media_type=mime,
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
