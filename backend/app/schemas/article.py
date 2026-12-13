"""Article, resolved link, backlink, footnote, revision, and media schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ActorSummary, TagSummary


class ArticleCreateRequest(BaseModel):
    """Payload to create a Markdown article."""

    title: str = Field(min_length=1, max_length=300)
    content_markdown: str = ""
    folder_id: UUID | None = None
    summary: str | None = None
    color: str | None = None
    icon: str | None = Field(default=None, max_length=48)
    tag_ids: list[UUID] = Field(default_factory=list)


class ArticleUpdateRequest(BaseModel):
    """Payload to update an article with optional optimistic locking and revision snapshot."""

    title: str | None = Field(default=None, min_length=1, max_length=300)
    content_markdown: str | None = None
    folder_id: UUID | None = None
    clear_folder: bool = False
    summary: str | None = None
    color: str | None = None
    icon: str | None = Field(default=None, max_length=48)
    is_pinned: bool | None = None
    sort_order: int | None = None
    tag_ids: list[UUID] | None = None
    create_revision: bool = False
    change_summary: str | None = Field(default=None, max_length=300)
    expected_version: int | None = Field(default=None, ge=1)


class ResolvedLinkResponse(BaseModel):
    """Resolved outgoing reference (`valid`, `broken`, or `restricted`)."""

    target_type: Literal["article", "source"]
    raw_target_id: UUID
    display_label: str
    link_kind: Literal["wikilink", "footnote"]
    footnote_key: str | None = None
    status: Literal["valid", "broken", "restricted"]
    target_project_id: UUID | None = None
    is_cross_project: bool = False
    resolved_title: str | None = None
    resolved_color: str | None = None
    resolved_summary: str | None = None


class BacklinkResponse(BaseModel):
    """Incoming reference from another accessible article."""

    source_article_id: UUID
    source_project_id: UUID
    title: str
    color: str | None = None
    is_cross_project: bool = False
    link_kind: Literal["wikilink", "footnote"]
    footnote_key: str | None = None


class FootnoteResponse(BaseModel):
    """Parsed footnote definition with optional linked storage source metadata."""

    key: str
    raw_text: str
    source_id: UUID | None = None
    source_title: str | None = None
    source_status: Literal["valid", "broken", "restricted"] | None = None


class ArticleSummaryResponse(BaseModel):
    """Compact article representation for folder trees and lists."""

    id: UUID
    project_id: UUID
    folder_id: UUID | None = None
    title: str
    summary: str | None = None
    color: str | None = None
    icon: str | None = None
    is_pinned: bool
    sort_order: int
    version: int
    tags: list[TagSummary] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ArticleDetailResponse(ArticleSummaryResponse):
    """Full article payload with resolved links, backlinks, and footnotes."""

    content_markdown: str
    resolved_links: list[ResolvedLinkResponse] = Field(default_factory=list)
    backlinks: list[BacklinkResponse] = Field(default_factory=list)
    footnotes: list[FootnoteResponse] = Field(default_factory=list)
    last_editor: ActorSummary | None = None


class ArticleRevisionResponse(BaseModel):
    """Article revision history entry."""

    id: UUID
    article_id: UUID
    version: int
    title: str
    change_summary: str | None = None
    actor: ActorSummary
    created_at: datetime


class ArticleRevisionDetailResponse(ArticleRevisionResponse):
    """Full revision snapshot including Markdown content."""

    content_markdown: str


class MediaAssetResponse(BaseModel):
    """Uploaded image asset metadata for Markdown editor and sticky notes."""

    id: UUID
    project_id: UUID
    file_name: str
    mime_type: str
    size_bytes: int
    width: int | None = None
    height: int | None = None
    url: str
    created_at: datetime
