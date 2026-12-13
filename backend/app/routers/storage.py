"""Storage subsystem router: Kanban columns, sources, uploads, crawl, and citations."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.routers.deps import get_current_actor
from app.schemas.common import ActorContext, PaginatedResponse
from app.schemas.storage import (
    CitationRequest,
    CitationResponse,
    KanbanColumnCreateRequest,
    KanbanColumnResponse,
    KanbanColumnUpdateRequest,
    PromoteLinkRequest,
    StorageCrawlTriggerRequest,
    StorageSourceCreateRequest,
    StorageSourceDetailResponse,
    StorageSourceSummaryResponse,
    StorageSourceUpdateRequest,
)
from app.services.storage_service import StorageService

router = APIRouter(prefix="/projects/{project_id}/storage", tags=["storage"])


@router.get("/columns", response_model=list[KanbanColumnResponse])
async def list_kanban_columns(
    project_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[KanbanColumnResponse]:
    """List Storage Kanban columns."""
    return await StorageService(db).list_columns(actor, project_id)


@router.post("/columns", response_model=KanbanColumnResponse, status_code=status.HTTP_201_CREATED)
async def create_kanban_column(
    project_id: UUID,
    payload: KanbanColumnCreateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> KanbanColumnResponse:
    """Create a Storage Kanban column."""
    return await StorageService(db).create_column(actor, project_id, payload)


@router.patch("/columns/{column_id}", response_model=KanbanColumnResponse)
async def update_kanban_column(
    project_id: UUID,
    column_id: UUID,
    payload: KanbanColumnUpdateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> KanbanColumnResponse:
    """Rename, recolor, or reorder a Kanban column."""
    return await StorageService(db).update_column(actor, project_id, column_id, payload)


@router.delete("/columns/{column_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_kanban_column(
    project_id: UUID,
    column_id: UUID,
    fallback_column_id: UUID | None = Query(default=None),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a Kanban column and move its sources to `fallback_column_id`."""
    await StorageService(db).delete_column(
        actor, project_id, column_id, fallback_column_id=fallback_column_id
    )


@router.get("/sources", response_model=PaginatedResponse[StorageSourceSummaryResponse])
async def list_sources(
    project_id: UUID,
    folder_id: str | None = Query(default=None),
    column_id: UUID | None = Query(default=None),
    source_type: Literal["url", "file", "snippet"] | None = Query(default=None),
    crawl_status: Literal["none", "pending", "crawling", "ready", "failed"] | None = Query(
        default=None
    ),
    tag_ids: list[UUID] | None = Query(default=None),
    q: str | None = Query(default=None),
    sort: Literal["uploaded_at", "source_published_at", "title", "sort_order"] = Query(
        default="uploaded_at"
    ),
    order: Literal["asc", "desc"] = Query(default="desc"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[StorageSourceSummaryResponse]:
    """List Storage sources supporting folder, Kanban column, type, crawl status, and sorting."""
    return await StorageService(db).list_sources(
        actor,
        project_id,
        folder_filter=folder_id,
        column_id=column_id,
        source_type=source_type,
        crawl_status=crawl_status,
        tag_ids=tag_ids,
        query=q,
        sort=sort,
        order=order,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/sources", response_model=StorageSourceDetailResponse, status_code=status.HTTP_201_CREATED
)
async def create_source(
    project_id: UUID,
    payload: StorageSourceCreateRequest,
    background_tasks: BackgroundTasks,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> StorageSourceDetailResponse:
    """Create a URL source (with optional crawl & crawl level config) or manual snippet."""
    return await StorageService(db).create_source(
        actor, project_id, payload, background_tasks=background_tasks
    )


@router.post(
    "/sources/upload",
    response_model=StorageSourceDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_file_source(
    project_id: UUID,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    folder_id: UUID | None = Form(default=None),
    kanban_column_id: UUID | None = Form(default=None),
    source_published_at: datetime | None = Form(default=None),
    color: str | None = Form(default=None),
    tag_ids: list[UUID] = Form(default_factory=list),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> StorageSourceDetailResponse:
    """Upload a document/image into Storage and extract searchable text."""
    content = await file.read()
    return await StorageService(db).upload_file_source(
        actor,
        project_id,
        file_name=file.filename or "upload.bin",
        mime_type=file.content_type or "application/octet-stream",
        content=content,
        title=title,
        folder_id=folder_id,
        kanban_column_id=kanban_column_id,
        source_published_at=source_published_at,
        color=color,
        tag_ids=tag_ids,
    )


@router.get("/sources/{source_id}", response_model=StorageSourceDetailResponse)
async def get_source(
    project_id: UUID,
    source_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> StorageSourceDetailResponse:
    """Get full Storage source details, crawled files, extracted links, and citations."""
    return await StorageService(db).get_source_detail(actor, project_id, source_id)


@router.patch("/sources/{source_id}", response_model=StorageSourceDetailResponse)
async def update_source(
    project_id: UUID,
    source_id: UUID,
    payload: StorageSourceUpdateRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> StorageSourceDetailResponse:
    """Update Storage source metadata, folder, Kanban column, color, or tags."""
    return await StorageService(db).update_source(actor, project_id, source_id, payload)


@router.delete("/sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_source(
    project_id: UUID,
    source_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a Storage source along with uploaded/crawled files and links."""
    await StorageService(db).delete_source(actor, project_id, source_id)


@router.post("/sources/{source_id}/crawl", response_model=StorageSourceDetailResponse)
async def trigger_source_crawl(
    project_id: UUID,
    source_id: UUID,
    payload: StorageCrawlTriggerRequest,
    background_tasks: BackgroundTasks,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> StorageSourceDetailResponse:
    """Start crawling a link-only URL source or re-crawl with updated level settings."""
    return await StorageService(db).trigger_crawl(
        actor, project_id, source_id, payload, background_tasks=background_tasks
    )


@router.get("/sources/{source_id}/download")
async def download_source_file(
    project_id: UUID,
    source_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Safely download the original file of a `source_type='file'` source."""
    data, filename, mime = await StorageService(db).download_source_file(
        actor, project_id, source_id
    )
    return Response(
        content=data,
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/sources/{source_id}/files/{file_id}/download")
async def download_crawled_file(
    project_id: UUID,
    source_id: UUID,
    file_id: UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Safely download a file/asset saved under a crawled URL source."""
    data, filename, mime = await StorageService(db).download_crawled_file(
        actor, project_id, source_id, file_id
    )
    return Response(
        content=data,
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post(
    "/sources/{source_id}/links/{link_id}/promote",
    response_model=StorageSourceDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def promote_extracted_link(
    project_id: UUID,
    source_id: UUID,
    link_id: UUID,
    payload: PromoteLinkRequest,
    background_tasks: BackgroundTasks,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> StorageSourceDetailResponse:
    """Promote an extracted hyperlink from a crawled source into a standalone source."""
    return await StorageService(db).promote_extracted_link(
        actor, project_id, source_id, link_id, payload, background_tasks=background_tasks
    )


@router.post("/sources/{source_id}/citation", response_model=CitationResponse)
async def build_citation(
    project_id: UUID,
    source_id: UUID,
    payload: CitationRequest,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> CitationResponse:
    """Generate Markdown quote + footnote citation `[^N]` from a Storage source."""
    return await StorageService(db).build_citation(actor, project_id, source_id, payload)
