"""Storage subsystem service: Kanban columns, sources, uploads, crawl, and citations."""

import asyncio
import re
from datetime import datetime
from pathlib import Path
from uuid import UUID

from fastapi import BackgroundTasks
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import (
    FileTooLargeError,
    NotFoundError,
    UnsupportedMediaTypeError,
    ValidationError,
)
from app.core.security import validate_color_value
from app.models.storage import (
    StorageKanbanColumn,
    StorageSource,
    StorageSourceFile,
    StorageSourceLink,
)
from app.repositories.folder_repo import FolderRepository
from app.repositories.project_repo import ProjectRepository
from app.repositories.storage_repo import StorageRepository
from app.schemas.common import ActorContext, CrawlConfigSchema, PaginatedResponse, TagSummary
from app.schemas.storage import (
    CitationRequest,
    CitationResponse,
    CitedByArticleSummary,
    KanbanColumnCreateRequest,
    KanbanColumnResponse,
    KanbanColumnUpdateRequest,
    PromoteLinkRequest,
    StorageCrawlTriggerRequest,
    StorageSourceCreateRequest,
    StorageSourceDetailResponse,
    StorageSourceFileResponse,
    StorageSourceLinkResponse,
    StorageSourceSummaryResponse,
    StorageSourceUpdateRequest,
)
from app.services.crawler_service import (
    CrawlerService,
    clamp_crawl_config,
    extract_text_from_file_bytes,
    run_background_crawl,
    validate_url_ssrf,
)
from app.services.file_storage_service import get_file_storage
from app.services.project_service import ProjectService, actor_to_summary
from app.services.sse_bus import get_sse_bus


def _slugify(value: str) -> str:
    """Build URL-safe column slug."""
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_") or "column"


class StorageService:
    """Manage Storage Kanban columns, sources, file uploads, crawling, and citations."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = StorageRepository(session)
        self.project_repo = ProjectRepository(session)
        self.folder_repo = FolderRepository(session)
        self.project_svc = ProjectService(session)

    # --- Kanban Columns ---
    async def list_columns(
        self, actor: ActorContext, project_id: UUID
    ) -> list[KanbanColumnResponse]:
        """List Storage Kanban columns with source counts."""
        await self.project_svc.require_access(actor, project_id, min_role="viewer")
        cols = await self.repo.list_columns(project_id)
        counts = await self.repo.get_column_source_counts(project_id)
        return [
            KanbanColumnResponse(
                id=c.id,
                project_id=c.project_id,
                name=c.name,
                slug=c.slug,
                color=c.color,
                sort_order=c.sort_order,
                is_default=c.is_default,
                source_count=counts.get(c.id, 0),
                created_at=c.created_at,
                updated_at=c.updated_at,
            )
            for c in cols
        ]

    async def create_column(
        self, actor: ActorContext, project_id: UUID, payload: KanbanColumnCreateRequest
    ) -> KanbanColumnResponse:
        """Create a custom Kanban column."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        existing = await self.repo.list_columns(project_id)
        sort_order = payload.sort_order if payload.sort_order is not None else len(existing)
        col = StorageKanbanColumn(
            project_id=project_id,
            name=payload.name.strip(),
            slug=_slugify(payload.name),
            color=validate_color_value(payload.color) or "neutral",
            sort_order=sort_order,
            is_default=len(existing) == 0,
        )
        self.session.add(col)
        await self.session.commit()
        await self.session.refresh(col)
        return KanbanColumnResponse(
            id=col.id,
            project_id=col.project_id,
            name=col.name,
            slug=col.slug,
            color=col.color,
            sort_order=col.sort_order,
            is_default=col.is_default,
            source_count=0,
            created_at=col.created_at,
            updated_at=col.updated_at,
        )

    async def update_column(
        self,
        actor: ActorContext,
        project_id: UUID,
        column_id: UUID,
        payload: KanbanColumnUpdateRequest,
    ) -> KanbanColumnResponse:
        """Rename, recolor, or reorder a Kanban column."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        col = await self.repo.get_column(project_id, column_id)
        if col is None:
            raise NotFoundError("Kanban column not found.")
        if payload.name is not None:
            col.name = payload.name.strip()
            col.slug = _slugify(col.name)
        if payload.color is not None:
            col.color = validate_color_value(payload.color) or col.color
        if payload.sort_order is not None:
            col.sort_order = payload.sort_order
        await self.session.commit()
        await self.session.refresh(col)
        counts = await self.repo.get_column_source_counts(project_id)
        return KanbanColumnResponse(
            id=col.id,
            project_id=col.project_id,
            name=col.name,
            slug=col.slug,
            color=col.color,
            sort_order=col.sort_order,
            is_default=col.is_default,
            source_count=counts.get(col.id, 0),
            created_at=col.created_at,
            updated_at=col.updated_at,
        )

    async def delete_column(
        self,
        actor: ActorContext,
        project_id: UUID,
        column_id: UUID,
        *,
        fallback_column_id: UUID | None = None,
    ) -> None:
        """Delete a Kanban column after reassigning its sources to a fallback column."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        cols = await self.repo.list_columns(project_id)
        if len(cols) <= 1:
            raise ValidationError("Cannot delete the last remaining Kanban column.")
        col = next((c for c in cols if c.id == column_id), None)
        if col is None:
            raise NotFoundError("Kanban column not found.")

        target_col = next((c for c in cols if c.id == fallback_column_id and c.id != col.id), None)
        if target_col is None:
            target_col = next(c for c in cols if c.id != col.id)

        await self.session.execute(
            update(StorageSource)
            .where(StorageSource.project_id == project_id, StorageSource.kanban_column_id == col.id)
            .values(kanban_column_id=target_col.id)
        )
        if col.is_default:
            target_col.is_default = True
        await self.session.delete(col)
        await self.session.commit()

    # --- Serialization Helpers ---
    def _to_summary(
        self,
        src: StorageSource,
        *,
        files_count: int = 0,
        links_count: int = 0,
        child_sources_count: int = 0,
    ) -> StorageSourceSummaryResponse:
        """Map StorageSource ORM entity to summary DTO."""
        cfg = CrawlConfigSchema.model_validate(src.crawl_config or {})
        return StorageSourceSummaryResponse(
            id=src.id,
            project_id=src.project_id,
            folder_id=src.folder_id,
            kanban_column_id=src.kanban_column_id,
            parent_source_id=src.parent_source_id,
            source_type=src.source_type,
            title=src.title,
            url=src.url,
            author=src.author,
            summary=src.summary,
            color=src.color,
            favicon_url=src.favicon_url,
            cover_image_url=src.cover_image_url,
            source_published_at=src.source_published_at,
            uploaded_at=src.uploaded_at,
            crawl_enabled=src.crawl_enabled,
            crawl_config=cfg,
            crawl_status=src.crawl_status,
            crawl_error=src.crawl_error,
            crawl_provider=src.crawl_provider,
            crawled_at=src.crawled_at,
            file_name=src.file_name,
            file_mime_type=src.file_mime_type,
            file_size_bytes=src.file_size_bytes,
            is_pinned=src.is_pinned,
            sort_order=src.sort_order,
            files_count=files_count,
            links_count=links_count,
            child_sources_count=child_sources_count,
            tags=[TagSummary(id=t.id, name=t.name, color=t.color) for t in src.tags],
            created_at=src.created_at,
            updated_at=src.updated_at,
        )

    def _to_file_response(
        self, project_id: UUID, f: StorageSourceFile
    ) -> StorageSourceFileResponse:
        """Map StorageSourceFile ORM entity to DTO."""
        return StorageSourceFileResponse(
            id=f.id,
            source_id=f.source_id,
            original_url=f.original_url,
            file_name=f.file_name,
            file_mime_type=f.file_mime_type,
            file_size_bytes=f.file_size_bytes,
            has_extracted_text=bool(f.extracted_text),
            download_url=f"/api/v1/projects/{project_id}/storage/sources/{f.source_id}/files/{f.id}/download",
            created_at=f.created_at,
        )

    def _to_link_response(self, lnk: StorageSourceLink) -> StorageSourceLinkResponse:
        """Map StorageSourceLink ORM entity to DTO."""
        link_type: str = (
            lnk.link_type if lnk.link_type in ("internal", "external", "asset") else "internal"
        )
        return StorageSourceLinkResponse(
            id=lnk.id,
            source_id=lnk.source_id,
            url=lnk.url,
            anchor_text=lnk.anchor_text,
            link_type=link_type,  # type: ignore[arg-type]
            depth=lnk.depth,
            child_source_id=lnk.child_source_id,
            created_at=lnk.created_at,
        )

    # --- Source CRUD & Crawl ---
    async def list_sources(
        self,
        actor: ActorContext,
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
    ) -> PaginatedResponse[StorageSourceSummaryResponse]:
        """List storage sources with folder, Kanban, type, crawl status, and sort options."""
        await self.project_svc.require_access(actor, project_id, min_role="viewer")
        items, total = await self.repo.list_sources(
            project_id,
            folder_filter=folder_filter,
            column_id=column_id,
            source_type=source_type,
            crawl_status=crawl_status,
            tag_ids=tag_ids,
            query=query,
            sort=sort,
            order=order,
            limit=limit,
            offset=offset,
        )
        files_map, links_map, children_map = await self.repo.get_artifact_counts(
            [item.id for item in items]
        )
        return PaginatedResponse(
            items=[
                self._to_summary(
                    item,
                    files_count=files_map.get(item.id, 0),
                    links_count=links_map.get(item.id, 0),
                    child_sources_count=children_map.get(item.id, 0),
                )
                for item in items
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def _resolve_folder_and_column(
        self, project_id: UUID, folder_id: UUID | None, column_id: UUID | None
    ) -> tuple[UUID | None, UUID | None]:
        """Validate optional `folder_id` (module=storage) and resolve default Kanban column."""
        if folder_id is not None:
            folder = await self.folder_repo.get_by_id(project_id, folder_id)
            if folder is None or folder.module != "storage":
                raise NotFoundError("Storage folder not found.")
        if column_id is not None:
            col = await self.repo.get_column(project_id, column_id)
            if col is None:
                raise NotFoundError("Kanban column not found.")
            resolved_col_id: UUID | None = col.id
        else:
            default_col = await self.repo.get_default_column(project_id)
            resolved_col_id = default_col.id if default_col else None
        return folder_id, resolved_col_id

    async def create_source(
        self,
        actor: ActorContext,
        project_id: UUID,
        payload: StorageSourceCreateRequest,
        *,
        background_tasks: BackgroundTasks | None = None,
        wait_for_crawl: bool = False,
    ) -> StorageSourceDetailResponse:
        """Create a Web URL source (optional crawl) or manual snippet.

        When `source_type == 'url'` and `enable_crawl == False`, only the URL and
        metadata are saved (`crawl_status = 'none'`) without making any network requests.
        When `enable_crawl == True`, crawl configuration is clamped and executed
        either in background (REST) or awaited directly (when `wait_for_crawl=True`).
        """
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        folder_id, col_id = await self._resolve_folder_and_column(
            project_id, payload.folder_id, payload.kanban_column_id
        )

        validated_url: str | None = None
        if payload.source_type == "url":
            if not payload.url or not payload.url.strip():
                raise ValidationError("URL is required when source_type is 'url'.")
            validated_url = await validate_url_ssrf(payload.url)
        elif not payload.title and not payload.content_markdown.strip():
            raise ValidationError("Provide a title or content for a manual snippet.")

        clamped_cfg = clamp_crawl_config(payload.crawl_config)
        will_crawl = payload.source_type == "url" and payload.enable_crawl
        tags = await self.project_repo.get_tags_by_ids(project_id, payload.tag_ids)

        source = StorageSource(
            project_id=project_id,
            folder_id=folder_id,
            kanban_column_id=col_id,
            source_type=payload.source_type,
            title=(payload.title or validated_url or "Untitled Snippet").strip()[:300],
            url=validated_url,
            author=payload.author,
            summary=payload.summary,
            content_markdown=payload.content_markdown,
            color=validate_color_value(payload.color),
            source_published_at=payload.source_published_at,
            crawl_enabled=will_crawl,
            crawl_config=clamped_cfg.model_dump() if will_crawl else {},
            crawl_status="pending" if will_crawl else "none",
            tags=tags,
            created_by_user_id=actor.user_id,
            created_by_bot_id=actor.bot_id,
        )
        self.session.add(source)
        await self.session.flush()
        await self.project_svc.record_activity(
            project_id=project_id,
            actor=actor,
            action="source.created",
            entity_type="source",
            entity_id=source.id,
            entity_title=source.title,
            metadata={"source_type": source.source_type, "crawl_enabled": will_crawl},
        )
        await self.session.commit()

        actor_summary = actor_to_summary(actor)
        await get_sse_bus().publish(
            project_id=project_id,
            event_name="source.created",
            entity_type="source",
            entity_id=source.id,
            actor=actor_summary,
        )

        if will_crawl:
            if wait_for_crawl:
                await CrawlerService(self.session).execute_crawl(
                    source.id, clamped_cfg, actor_summary=actor_summary
                )
            elif background_tasks is not None:
                background_tasks.add_task(
                    run_background_crawl, source.id, clamped_cfg.model_dump(), actor_summary
                )

        return await self.get_source_detail(actor, project_id, source.id)

    async def upload_file_source(
        self,
        actor: ActorContext,
        project_id: UUID,
        *,
        file_name: str,
        mime_type: str,
        content: bytes,
        title: str | None = None,
        folder_id: UUID | None = None,
        kanban_column_id: UUID | None = None,
        source_published_at: datetime | None = None,
        color: str | None = None,
        tag_ids: list[UUID] | None = None,
    ) -> StorageSourceDetailResponse:
        """Upload a document or image into Storage, persist bytes, and extract text."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        settings = get_settings()

        if len(content) > settings.max_upload_size_bytes:
            raise FileTooLargeError(
                f"File exceeds max upload limit of {settings.MAX_UPLOAD_SIZE_MB} MB."
            )
        ext = Path(file_name).suffix.lower().lstrip(".")
        if ext not in settings.allowed_upload_extensions_set:
            raise UnsupportedMediaTypeError(f"Unsupported file extension '.{ext}'.")

        resolved_folder, resolved_col = await self._resolve_folder_and_column(
            project_id, folder_id, kanban_column_id
        )
        storage_key = await get_file_storage().save_bytes(content, subdir="sources", extension=ext)
        extracted_text = await asyncio.to_thread(extract_text_from_file_bytes, content, ext)
        tags = await self.project_repo.get_tags_by_ids(project_id, tag_ids or [])

        source = StorageSource(
            project_id=project_id,
            folder_id=resolved_folder,
            kanban_column_id=resolved_col,
            source_type="file",
            title=(title or Path(file_name).stem or file_name).strip()[:300],
            summary=extracted_text[:280].replace("\n", " ") if extracted_text else None,
            content_markdown=extracted_text,
            color=validate_color_value(color),
            source_published_at=source_published_at,
            crawl_enabled=False,
            crawl_config={},
            crawl_status="none",
            file_storage_key=storage_key,
            file_name=Path(file_name).name[:255],
            file_mime_type=mime_type[:120],
            file_size_bytes=len(content),
            tags=tags,
            created_by_user_id=actor.user_id,
            created_by_bot_id=actor.bot_id,
        )
        self.session.add(source)
        await self.session.flush()
        await self.project_svc.record_activity(
            project_id=project_id,
            actor=actor,
            action="source.uploaded",
            entity_type="source",
            entity_id=source.id,
            entity_title=source.title,
            metadata={"file_name": source.file_name, "size_bytes": source.file_size_bytes},
        )
        await self.session.commit()

        await get_sse_bus().publish(
            project_id=project_id,
            event_name="source.created",
            entity_type="source",
            entity_id=source.id,
            actor=actor_to_summary(actor),
        )
        return await self.get_source_detail(actor, project_id, source.id)

    async def get_source_detail(
        self, actor: ActorContext, project_id: UUID, source_id: UUID
    ) -> StorageSourceDetailResponse:
        """Fetch StorageSource details with crawled files, links, subpages, and citations."""
        await self.project_svc.require_access(actor, project_id, min_role="viewer")
        src = await self.repo.get_source(project_id, source_id, with_artifacts=True)
        if src is None:
            raise NotFoundError("Storage source not found.")

        accessible_pids = await self.project_repo.list_accessible_project_ids(actor)
        citing_rows = await self.repo.list_citing_articles(src.id, accessible_pids)
        cited_by = [
            CitedByArticleSummary(
                article_id=art.id,
                title=art.title,
                link_kind=lnk.link_kind,
                footnote_key=lnk.footnote_key,
            )
            for lnk, art in citing_rows
        ]
        summary_dto = self._to_summary(
            src,
            files_count=len(src.crawled_files),
            links_count=len(src.extracted_links),
            child_sources_count=len(src.child_sources),
        )
        return StorageSourceDetailResponse(
            **summary_dto.model_dump(),
            content_markdown=src.content_markdown,
            crawled_files=[self._to_file_response(project_id, f) for f in src.crawled_files],
            extracted_links=[self._to_link_response(lnk) for lnk in src.extracted_links],
            child_sources=[self._to_summary(c) for c in src.child_sources],
            cited_by_articles=cited_by,
        )

    async def update_source(
        self,
        actor: ActorContext,
        project_id: UUID,
        source_id: UUID,
        payload: StorageSourceUpdateRequest,
    ) -> StorageSourceDetailResponse:
        """Update StorageSource fields, folder, Kanban column, color, or tags."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        src = await self.repo.get_source(project_id, source_id, with_artifacts=False)
        if src is None:
            raise NotFoundError("Storage source not found.")

        if payload.title is not None:
            src.title = payload.title.strip()
        if payload.author is not None:
            src.author = payload.author
        if payload.summary is not None:
            src.summary = payload.summary
        if payload.content_markdown is not None:
            src.content_markdown = payload.content_markdown
        if payload.source_published_at is not None:
            src.source_published_at = payload.source_published_at
        if payload.clear_folder:
            src.folder_id = None
        elif payload.folder_id is not None:
            folder = await self.folder_repo.get_by_id(project_id, payload.folder_id)
            if folder is None or folder.module != "storage":
                raise NotFoundError("Storage folder not found.")
            src.folder_id = folder.id
        if payload.kanban_column_id is not None:
            col = await self.repo.get_column(project_id, payload.kanban_column_id)
            if col is None:
                raise NotFoundError("Kanban column not found.")
            src.kanban_column_id = col.id
        if payload.color is not None:
            src.color = validate_color_value(payload.color)
        if payload.tag_ids is not None:
            src.tags = await self.project_repo.get_tags_by_ids(project_id, payload.tag_ids)
        if payload.is_pinned is not None:
            src.is_pinned = payload.is_pinned
        if payload.sort_order is not None:
            src.sort_order = payload.sort_order

        await self.session.commit()
        await get_sse_bus().publish(
            project_id=project_id,
            event_name="source.updated",
            entity_type="source",
            entity_id=src.id,
            actor=actor_to_summary(actor),
        )
        return await self.get_source_detail(actor, project_id, src.id)

    async def delete_source(self, actor: ActorContext, project_id: UUID, source_id: UUID) -> None:
        """Delete a StorageSource along with uploaded bytes and crawled asset files."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        src = await self.repo.get_source(project_id, source_id, with_artifacts=True)
        if src is None:
            raise NotFoundError("Storage source not found.")

        storage_backend = get_file_storage()
        if src.file_storage_key:
            await storage_backend.delete_key(src.file_storage_key)
        for crawled_file in src.crawled_files:
            await storage_backend.delete_key(crawled_file.file_storage_key)

        await self.project_svc.record_activity(
            project_id=project_id,
            actor=actor,
            action="source.deleted",
            entity_type="source",
            entity_id=src.id,
            entity_title=src.title,
        )
        await self.session.delete(src)
        await self.session.commit()

        await get_sse_bus().publish(
            project_id=project_id,
            event_name="source.deleted",
            entity_type="source",
            entity_id=source_id,
            actor=actor_to_summary(actor),
        )

    async def trigger_crawl(
        self,
        actor: ActorContext,
        project_id: UUID,
        source_id: UUID,
        payload: StorageCrawlTriggerRequest,
        *,
        background_tasks: BackgroundTasks | None = None,
    ) -> StorageSourceDetailResponse:
        """Enable or re-run URL crawling with specified crawl level configuration."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        src = await self.repo.get_source(project_id, source_id, with_artifacts=False)
        if src is None:
            raise NotFoundError("Storage source not found.")
        if src.source_type != "url" or not src.url:
            raise ValidationError("Only URL sources can be crawled.")

        clamped = clamp_crawl_config(payload.crawl_config)
        src.crawl_enabled = True
        src.crawl_config = clamped.model_dump()
        src.crawl_status = "pending"
        src.crawl_error = None
        await self.session.commit()

        actor_summary = actor_to_summary(actor)
        if payload.wait_for_crawl or background_tasks is None:
            await CrawlerService(self.session).execute_crawl(
                src.id, clamped, actor_summary=actor_summary
            )
        else:
            background_tasks.add_task(
                run_background_crawl, src.id, clamped.model_dump(), actor_summary
            )
        return await self.get_source_detail(actor, project_id, src.id)

    async def download_source_file(
        self, actor: ActorContext, project_id: UUID, source_id: UUID
    ) -> tuple[bytes, str, str]:
        """Read bytes for an uploaded `source_type='file'` source."""
        await self.project_svc.require_access(actor, project_id, min_role="viewer")
        src = await self.repo.get_source(project_id, source_id)
        if src is None or src.source_type != "file" or not src.file_storage_key:
            raise NotFoundError("Source file not found.")
        data = await get_file_storage().read_bytes(src.file_storage_key)
        return data, src.file_name or "download", src.file_mime_type or "application/octet-stream"

    async def download_crawled_file(
        self, actor: ActorContext, project_id: UUID, source_id: UUID, file_id: UUID
    ) -> tuple[bytes, str, str]:
        """Read bytes for a `StorageSourceFile` saved under a crawled URL source."""
        await self.project_svc.require_access(actor, project_id, min_role="viewer")
        src = await self.repo.get_source(project_id, source_id)
        if src is None:
            raise NotFoundError("Storage source not found.")
        crawled_file = await self.repo.get_crawled_file(source_id, file_id)
        if crawled_file is None:
            raise NotFoundError("Crawled file not found.")
        data = await get_file_storage().read_bytes(crawled_file.file_storage_key)
        return data, crawled_file.file_name, crawled_file.file_mime_type

    async def promote_extracted_link(
        self,
        actor: ActorContext,
        project_id: UUID,
        source_id: UUID,
        link_id: UUID,
        payload: PromoteLinkRequest,
        *,
        background_tasks: BackgroundTasks | None = None,
    ) -> StorageSourceDetailResponse:
        """Promote an extracted URL from `StorageSourceLink` into a standalone StorageSource."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        parent_src = await self.repo.get_source(project_id, source_id)
        if parent_src is None:
            raise NotFoundError("Storage source not found.")
        link = await self.repo.get_extracted_link(source_id, link_id)
        if link is None:
            raise NotFoundError("Extracted link not found.")

        created = await self.create_source(
            actor,
            project_id,
            StorageSourceCreateRequest(
                source_type="url",
                title=link.anchor_text or link.url,
                url=link.url,
                folder_id=payload.folder_id or parent_src.folder_id,
                kanban_column_id=payload.kanban_column_id or parent_src.kanban_column_id,
                color=parent_src.color,
                enable_crawl=payload.enable_crawl,
                crawl_config=payload.crawl_config,
            ),
            background_tasks=background_tasks,
        )
        link.child_source_id = created.id
        await self.session.commit()
        return created

    async def build_citation(
        self,
        actor: ActorContext,
        project_id: UUID,
        source_id: UUID,
        payload: CitationRequest,
    ) -> CitationResponse:
        """Generate blockquote + Markdown footnote citation `[^N]` linked to a StorageSource."""
        await self.project_svc.require_access(actor, project_id, min_role="viewer")
        src = await self.repo.get_source(project_id, source_id)
        if src is None:
            raise NotFoundError("Storage source not found.")

        fn_key = str(payload.next_footnote_index)
        excerpt = (
            payload.excerpt or src.summary or src.content_markdown[:240] or src.title
        ).strip()
        src_date = (
            src.source_published_at.strftime("%Y-%m-%d") if src.source_published_at else "N/A"
        )
        upload_date = src.uploaded_at.strftime("%Y-%m-%d")

        inline_md = f"> {excerpt} [^{fn_key}]"
        fn_def = (
            f"[^{fn_key}]: [[source:{src.id}|{src.title}]] — "
            f"Nguồn: {src_date} | Upload: {upload_date}"
        )
        return CitationResponse(
            footnote_key=fn_key,
            inline_markdown=inline_md,
            footnote_definition=fn_def,
            combined_snippet=f"{inline_md}\n\n{fn_def}",
        )
