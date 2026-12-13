"""Shared Pydantic schemas, actor context, pagination, and crawl configuration."""

from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class PaginatedResponse[T](BaseModel):
    """Standard paginated list response envelope."""

    items: list[T]
    total: int
    limit: int
    offset: int


class ErrorDetail(BaseModel):
    """Structured error body."""

    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    """Standardized API error wrapper."""

    error: ErrorDetail


class ActorSummary(BaseModel):
    """Human user or AI Agent Bot attribution metadata."""

    type: Literal["user", "agent"]
    id: UUID | None = None
    name: str
    handle: str | None = None
    color: str | None = None


class TagSummary(BaseModel):
    """Compact tag metadata embedded in sources and articles."""

    id: UUID
    name: str
    color: str


class CrawlConfigSchema(BaseModel):
    """Configuration controlling optional multi-level URL crawling.

    Attributes:
        level: Crawl depth mode (`page_only`, `page_with_assets`, `subpages`).
        save_files: Whether to download and attach files/images/PDFs from crawled pages.
        save_links: Whether to persist extracted hyperlinks under the source.
        max_depth: Maximum BFS depth when `level='subpages'`.
        max_pages: Maximum pages to crawl when `level='subpages'`.
        same_domain_only: Restrict subpage crawling to the origin host.
        use_fallback: Whether to invoke configured fallback crawler if HTML body is empty.
    """

    level: Literal["page_only", "page_with_assets", "subpages"] = "page_with_assets"
    save_files: bool = True
    save_links: bool = True
    max_depth: int = Field(default=1, ge=1, le=5)
    max_pages: int = Field(default=5, ge=1, le=100)
    same_domain_only: bool = True
    use_fallback: bool = False


@dataclass(slots=True)
class ActorContext:
    """Resolved execution identity for RBAC, audit logging, and cross-project checks.

    Attributes:
        actor_type: Either `'user'` or `'agent'`.
        user_id: Human user ID (present for user JWT or user-scoped PAT).
        bot_id: AI Agent Bot ID (present when acting as an agent bot).
        display_name: Display name for activity/SSE attribution.
        handle: Username or bot handle.
        scopes: Granted MCP scopes (empty means full REST user access).
        project_scope_mode: `'all'` or `'selected'` (used for MCP tokens).
        allowed_project_ids: Explicit project allowlist when `project_scope_mode='selected'`.
    """

    actor_type: Literal["user", "agent"]
    user_id: UUID | None = None
    bot_id: UUID | None = None
    display_name: str = ""
    handle: str = ""
    scopes: tuple[str, ...] = ()
    project_scope_mode: str = "all"
    allowed_project_ids: frozenset[UUID] | None = None
