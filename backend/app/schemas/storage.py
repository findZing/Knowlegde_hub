"""Storage subsystem schemas: Kanban columns, sources, crawled files/links, citations."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import CrawlConfigSchema, TagSummary


class KanbanColumnCreateRequest(BaseModel):
    """Payload to create a custom Storage Kanban column."""

    name: str = Field(min_length=1, max_length=80)
    color: str = "neutral"
    sort_order: int | None = None


class KanbanColumnUpdateRequest(BaseModel):
    """Payload to rename, recolor, or reorder a Storage Kanban column."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    color: str | None = None
    sort_order: int | None = None


class KanbanColumnResponse(BaseModel):
    """Storage Kanban column details."""

    id: UUID
    project_id: UUID
    name: str
    slug: str
    color: str
    sort_order: int
    is_default: bool
    source_count: int = 0
    created_at: datetime
    updated_at: datetime


class StorageSourceCreateRequest(BaseModel):
    """Payload to create a Web URL source (with optional crawl) or manual snippet."""

    source_type: Literal["url", "snippet"] = "url"
    title: str | None = Field(default=None, max_length=300)
    url: str | None = None
    author: str | None = Field(default=None, max_length=200)
    summary: str | None = None
    content_markdown: str = ""
    source_published_at: datetime | None = None
    folder_id: UUID | None = None
    kanban_column_id: UUID | None = None
    color: str | None = None
    tag_ids: list[UUID] = Field(default_factory=list)
    enable_crawl: bool = False
    crawl_config: CrawlConfigSchema = Field(default_factory=CrawlConfigSchema)


class StorageSourceUpdateRequest(BaseModel):
    """Payload to update storage source metadata, folder, Kanban column, or tags."""

    title: str | None = Field(default=None, min_length=1, max_length=300)
    author: str | None = Field(default=None, max_length=200)
    summary: str | None = None
    content_markdown: str | None = None
    source_published_at: datetime | None = None
    folder_id: UUID | None = None
    clear_folder: bool = False
    kanban_column_id: UUID | None = None
    color: str | None = None
    tag_ids: list[UUID] | None = None
    is_pinned: bool | None = None
    sort_order: int | None = None


class StorageCrawlTriggerRequest(BaseModel):
    """Payload to trigger initial crawl or re-crawl on a URL source."""

    crawl_config: CrawlConfigSchema = Field(default_factory=CrawlConfigSchema)
    wait_for_crawl: bool = False


class StorageSourceFileResponse(BaseModel):
    """File/asset downloaded and stored under a crawled URL source."""

    id: UUID
    source_id: UUID
    original_url: str
    file_name: str
    file_mime_type: str
    file_size_bytes: int
    has_extracted_text: bool = False
    download_url: str
    created_at: datetime


class StorageSourceLinkResponse(BaseModel):
    """Hyperlink extracted during URL crawling."""

    id: UUID
    source_id: UUID
    url: str
    anchor_text: str | None = None
    link_type: Literal["internal", "external", "asset"]
    depth: int
    child_source_id: UUID | None = None
    created_at: datetime


class PromoteLinkRequest(BaseModel):
    """Payload to promote an extracted link into an independent StorageSource."""

    folder_id: UUID | None = None
    kanban_column_id: UUID | None = None
    enable_crawl: bool = False
    crawl_config: CrawlConfigSchema = Field(default_factory=CrawlConfigSchema)


class CitedByArticleSummary(BaseModel):
    """Compact info about an article citing a storage source."""

    article_id: UUID
    title: str
    link_kind: str
    footnote_key: str | None = None


class StorageSourceSummaryResponse(BaseModel):
    """List/Kanban/Grid item representation of a StorageSource."""

    id: UUID
    project_id: UUID
    folder_id: UUID | None = None
    kanban_column_id: UUID | None = None
    parent_source_id: UUID | None = None
    source_type: str
    title: str
    url: str | None = None
    author: str | None = None
    summary: str | None = None
    color: str | None = None
    favicon_url: str | None = None
    cover_image_url: str | None = None
    source_published_at: datetime | None = None
    uploaded_at: datetime
    crawl_enabled: bool
    crawl_config: CrawlConfigSchema
    crawl_status: str
    crawl_error: str | None = None
    crawl_provider: str | None = None
    crawled_at: datetime | None = None
    file_name: str | None = None
    file_mime_type: str | None = None
    file_size_bytes: int | None = None
    is_pinned: bool
    sort_order: int
    files_count: int = 0
    links_count: int = 0
    child_sources_count: int = 0
    tags: list[TagSummary] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class StorageSourceDetailResponse(StorageSourceSummaryResponse):
    """Full StorageSource detail including extracted content and crawl artifacts."""

    content_markdown: str
    crawled_files: list[StorageSourceFileResponse] = Field(default_factory=list)
    extracted_links: list[StorageSourceLinkResponse] = Field(default_factory=list)
    child_sources: list[StorageSourceSummaryResponse] = Field(default_factory=list)
    cited_by_articles: list[CitedByArticleSummary] = Field(default_factory=list)


class CitationRequest(BaseModel):
    """Payload to generate a Markdown excerpt + footnote citation for a source."""

    excerpt: str | None = None
    next_footnote_index: int = Field(default=1, ge=1, le=9999)


class CitationResponse(BaseModel):
    """Generated Markdown inline citation and footnote definition block."""

    footnote_key: str
    inline_markdown: str
    footnote_definition: str
    combined_snippet: str
