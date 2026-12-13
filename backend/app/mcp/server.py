"""Streamable HTTP MCPServer exposing 4 groups of Knowledge Hub tools and resources."""

import logging
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.exceptions import AppError
from app.mcp.auth import get_mcp_actor
from app.repositories.project_repo import ProjectRepository
from app.schemas.article import ArticleCreateRequest, ArticleUpdateRequest
from app.schemas.board import (
    BoardCreateRequest,
    BoardEdgeCreateRequest,
    BoardEdgeUpdateRequest,
    BoardNodeCreateItem,
    BoardNodesAddRequest,
)
from app.schemas.common import ActorContext, CrawlConfigSchema
from app.schemas.folder import FolderCreateRequest
from app.schemas.storage import (
    CitationRequest,
    StorageCrawlTriggerRequest,
    StorageSourceCreateRequest,
    StorageSourceUpdateRequest,
)
from app.services.article_service import ArticleService
from app.services.board_service import BoardService
from app.services.folder_service import FolderService
from app.services.project_service import ProjectService
from app.services.search_service import SearchService
from app.services.storage_service import StorageService

logger = logging.getLogger(__name__)

_settings = get_settings()
mcp_server = MCPServer(
    name=_settings.MCP_SERVER_NAME,
    instructions=(
        "Knowledge Hub MCP server. Discover projects, search sources and articles, "
        "crawl optional URLs with configurable depth, author Markdown articles with "
        "[[article:uuid|Title]] / [[source:uuid|Title]] links and [^N] footnotes, "
        "and curate Visual Boards."
    ),
)


async def _run_tool(
    fn: Callable[[AsyncSession, ActorContext], Awaitable[Any]],
) -> dict[str, Any]:
    """Execute a tool handler inside an async DB session with standardized error formatting."""
    actor = get_mcp_actor()
    session_factory = get_session_factory()
    try:
        async with session_factory() as session:
            result = await fn(session, actor)
            return {"ok": True, "data": result}
    except AppError as exc:
        return {
            "ok": False,
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
        }
    except Exception as exc:
        logger.exception("Unhandled error in MCP tool execution", exc_info=exc)
        return {
            "ok": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected internal error occurred while executing the tool.",
                "details": {},
            },
        }


async def _resolve_tag_ids_by_names(
    session: AsyncSession, project_id: UUID, tag_names: list[str] | None
) -> list[UUID] | None:
    """Resolve existing project tag names to UUIDs (creating missing tags if needed)."""
    if tag_names is None:
        return None
    repo = ProjectRepository(session)
    from app.models.project import Tag

    ids: list[UUID] = []
    for raw_name in tag_names:
        cleaned = raw_name.strip()
        if not cleaned:
            continue
        existing = await repo.get_tag_by_name(project_id, cleaned)
        if existing is None:
            existing = Tag(project_id=project_id, name=cleaned, color="neutral")
            session.add(existing)
            await session.flush()
        ids.append(existing.id)
    return ids


# ==============================================================================
# Group 1: Discovery, Search & Pull Context (mcp:read)
# ==============================================================================


@mcp_server.tool()
async def list_projects(include_archived: bool = False) -> dict[str, Any]:
    """List Knowledge Hub projects accessible to the authenticated MCP token.

    Args:
        include_archived: Include archived projects if True.

    Returns:
        dict[str, Any]: Standardized payload containing accessible projects and counts.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        svc = ProjectService(session)
        items = await svc.list_projects(actor, filter_mode="all")
        if include_archived:
            archived = await svc.list_projects(actor, filter_mode="archived")
            items = [*items, *archived]
        return {"projects": [p.model_dump(mode="json") for p in items]}

    return await _run_tool(_impl)


@mcp_server.tool()
async def get_project_structure(project_id: str) -> dict[str, Any]:
    """Pull folder trees (storage, articles, boards), Storage Kanban columns, and tags.

    Args:
        project_id: Target project UUID.

    Returns:
        dict[str, Any]: Project folder hierarchy, Kanban columns, and colored tags.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        pid = UUID(project_id)
        folder_svc = FolderService(session)
        storage_svc = StorageService(session)
        project_svc = ProjectService(session)
        return {
            "folders_by_module": {
                "storage": [
                    f.model_dump(mode="json")
                    for f in await folder_svc.list_tree(actor, pid, "storage")
                ],
                "articles": [
                    f.model_dump(mode="json")
                    for f in await folder_svc.list_tree(actor, pid, "articles")
                ],
                "boards": [
                    f.model_dump(mode="json")
                    for f in await folder_svc.list_tree(actor, pid, "boards")
                ],
            },
            "kanban_columns": [
                c.model_dump(mode="json") for c in await storage_svc.list_columns(actor, pid)
            ],
            "tags": [t.model_dump(mode="json") for t in await project_svc.list_tags(actor, pid)],
        }

    return await _run_tool(_impl)


@mcp_server.tool()
async def search_knowledge(
    query: str,
    project_id: str | None = None,
    scope: Literal["project", "accessible"] = "accessible",
    types: list[str] | None = None,
    mode: Literal["hybrid", "fts", "semantic"] = "hybrid",
    limit: int = 20,
) -> dict[str, Any]:
    """Search across Storage sources, Articles, Boards, and Projects.

    Args:
        query: Search query string.
        project_id: Optional active project UUID (required when `scope='project'`).
        scope: `'project'` restricts to `project_id`; `'accessible'` covers permitted projects.
        types: Optional list subset of `['source', 'article', 'board', 'project']`.
        mode: Search strategy (`hybrid`, `fts`, `semantic`).
        limit: Max hits to return.

    Returns:
        dict[str, Any]: Ranked search hits with snippets and timestamps.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        pid = UUID(project_id) if project_id else None
        effective_scope: Literal["current_project", "all"] = (
            "current_project" if scope == "project" else "all"
        )
        res = await SearchService(session).search(
            actor,
            query=query,
            scope=effective_scope,
            project_id=pid,
            types=types,
            mode=mode,
            limit=limit,
        )
        return res.model_dump(mode="json")

    return await _run_tool(_impl)


@mcp_server.tool()
async def get_source(
    project_id: str,
    source_id: str,
    include_content: bool = True,
    include_crawl_artifacts: bool = True,
) -> dict[str, Any]:
    """Read a Storage source including timestamps, crawl artifacts, and citations.

    Args:
        project_id: Project UUID.
        source_id: StorageSource UUID.
        include_content: Include full `content_markdown` if True.
        include_crawl_artifacts: Include `crawled_files`, `extracted_links`, and `child_sources`.

    Returns:
        dict[str, Any]: StorageSource details.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        detail = await StorageService(session).get_source_detail(
            actor, UUID(project_id), UUID(source_id)
        )
        data = detail.model_dump(mode="json")
        if not include_content:
            data.pop("content_markdown", None)
        if not include_crawl_artifacts:
            data.pop("crawled_files", None)
            data.pop("extracted_links", None)
            data.pop("child_sources", None)
        return data

    return await _run_tool(_impl)


@mcp_server.tool()
async def get_article(
    project_id: str,
    article_id: str,
    include_linked_summaries: bool = True,
) -> dict[str, Any]:
    """Read a Markdown article along with resolved wiki-links, footnotes, and backlinks.

    Args:
        project_id: Project UUID.
        article_id: Article UUID.
        include_linked_summaries: Include `resolved_links`, `footnotes`, and `backlinks` if True.

    Returns:
        dict[str, Any]: Full article payload.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        detail = await ArticleService(session).get_article(
            actor, UUID(project_id), UUID(article_id)
        )
        data = detail.model_dump(mode="json")
        if not include_linked_summaries:
            data.pop("resolved_links", None)
            data.pop("backlinks", None)
        return data

    return await _run_tool(_impl)


@mcp_server.tool()
async def get_knowledge_graph(
    project_id: str,
    article_id: str | None = None,
    depth: int = 1,
    include_sources: bool = True,
    include_cross_project: bool = True,
) -> dict[str, Any]:
    """Pull Obsidian-style Local Graph (around `article_id`) or Global Project Graph.

    Args:
        project_id: Project UUID.
        article_id: Optional root Article UUID (omit for project-wide Global Graph).
        depth: Hop radius (1-3) for Local Graph.
        include_sources: Include cited Storage sources as nodes.
        include_cross_project: Include accessible cross-project nodes.

    Returns:
        dict[str, Any]: Graph `{nodes, edges}` payload.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        svc = ArticleService(session)
        pid = UUID(project_id)
        if article_id:
            graph = await svc.get_local_graph(
                actor,
                pid,
                UUID(article_id),
                depth=depth,
                include_sources=include_sources,
                include_cross_project=include_cross_project,
            )
        else:
            graph = await svc.get_global_graph(
                actor,
                pid,
                include_sources=include_sources,
                include_cross_project=include_cross_project,
            )
        return graph.model_dump(mode="json")

    return await _run_tool(_impl)


@mcp_server.tool()
async def get_board(project_id: str, board_id: str) -> dict[str, Any]:
    """Pull complete Visual Board structure with nodes, auto/manual edges, and notes.

    Args:
        project_id: Project UUID.
        board_id: Board UUID.

    Returns:
        dict[str, Any]: Complete BoardDetailResponse payload.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        detail = await BoardService(session).get_board_detail(
            actor, UUID(project_id), UUID(board_id)
        )
        return detail.model_dump(mode="json")

    return await _run_tool(_impl)


# ==============================================================================
# Group 2: Storage & Crawl (mcp:write)
# ==============================================================================


@mcp_server.tool()
async def create_folder(
    project_id: str,
    module: Literal["storage", "articles", "boards"],
    name: str,
    parent_id: str | None = None,
    color: str = "neutral",
) -> dict[str, Any]:
    """Create a folder inside `storage`, `articles`, or `boards` of a project.

    Args:
        project_id: Project UUID.
        module: Target module (`storage`, `articles`, `boards`).
        name: Folder display name.
        parent_id: Optional parent folder UUID.
        color: Accent color preset or `#RRGGBB` hex.

    Returns:
        dict[str, Any]: Created folder record.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        folder = await FolderService(session).create_folder(
            actor,
            UUID(project_id),
            FolderCreateRequest(
                module=module,
                parent_id=UUID(parent_id) if parent_id else None,
                name=name,
                color=color,
            ),
        )
        return folder.model_dump(mode="json")

    return await _run_tool(_impl)


@mcp_server.tool()
async def add_storage_source(
    project_id: str,
    source_type: Literal["url", "snippet"] = "url",
    title: str | None = None,
    url: str | None = None,
    content_markdown: str = "",
    source_published_at: str | None = None,
    folder_id: str | None = None,
    kanban_column_id: str | None = None,
    tag_names: list[str] | None = None,
    color: str | None = None,
    enable_crawl: bool = False,
    crawl_config: dict[str, Any] | None = None,
    wait_for_crawl: bool = False,
) -> dict[str, Any]:
    """Add a Web URL (with optional crawl & level settings) or manual snippet to Storage.

    Args:
        project_id: Project UUID.
        source_type: `'url'` or `'snippet'`.
        title: Optional title (defaults to URL or extracted page title).
        url: Source URL (required for `source_type='url'`).
        content_markdown: Snippet content or initial notes.
        source_published_at: Optional ISO-8601 source publication timestamp.
        folder_id: Optional Storage folder UUID.
        kanban_column_id: Optional Kanban column UUID.
        tag_names: Optional list of tag names (auto-created if missing).
        color: Optional accent color preset or `#RRGGBB`.
        enable_crawl: False saves only the URL link & metadata; True triggers crawl.
        crawl_config: Crawl options (`level`, `save_files`, `save_links`, `max_depth`,
            `max_pages`, `same_domain_only`, `use_fallback`).
        wait_for_crawl: If True and `enable_crawl` is True, await completion before returning.

    Returns:
        dict[str, Any]: Created StorageSource details.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        pid = UUID(project_id)
        tag_ids = await _resolve_tag_ids_by_names(session, pid, tag_names) or []
        pub_dt = datetime.fromisoformat(source_published_at) if source_published_at else None
        cfg = CrawlConfigSchema.model_validate(crawl_config or {})
        detail = await StorageService(session).create_source(
            actor,
            pid,
            StorageSourceCreateRequest(
                source_type=source_type,
                title=title,
                url=url,
                content_markdown=content_markdown,
                source_published_at=pub_dt,
                folder_id=UUID(folder_id) if folder_id else None,
                kanban_column_id=UUID(kanban_column_id) if kanban_column_id else None,
                color=color,
                tag_ids=tag_ids,
                enable_crawl=enable_crawl,
                crawl_config=cfg,
            ),
            wait_for_crawl=wait_for_crawl,
        )
        return detail.model_dump(mode="json")

    return await _run_tool(_impl)


@mcp_server.tool()
async def trigger_source_crawl(
    project_id: str,
    source_id: str,
    crawl_config: dict[str, Any] | None = None,
    wait_for_crawl: bool = True,
) -> dict[str, Any]:
    """Trigger initial crawl (on a link-only URL) or re-crawl with specified crawl settings.

    Args:
        project_id: Project UUID.
        source_id: StorageSource UUID.
        crawl_config: Crawl settings (`level`, `save_files`, `save_links`, `max_depth`,
            `max_pages`, `same_domain_only`, `use_fallback`).
        wait_for_crawl: Whether to wait for completion before returning.

    Returns:
        dict[str, Any]: Updated StorageSource including crawled files, links, and subpages.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        cfg = CrawlConfigSchema.model_validate(crawl_config or {})
        detail = await StorageService(session).trigger_crawl(
            actor,
            UUID(project_id),
            UUID(source_id),
            StorageCrawlTriggerRequest(crawl_config=cfg, wait_for_crawl=wait_for_crawl),
        )
        return detail.model_dump(mode="json")

    return await _run_tool(_impl)


@mcp_server.tool()
async def update_storage_source(
    project_id: str,
    source_id: str,
    title: str | None = None,
    summary: str | None = None,
    folder_id: str | None = None,
    kanban_column_id: str | None = None,
    tag_names: list[str] | None = None,
    color: str | None = None,
    source_published_at: str | None = None,
) -> dict[str, Any]:
    """Update a Storage source's classification, Kanban column, tags, summary, or color.

    Args:
        project_id: Project UUID.
        source_id: StorageSource UUID.
        title: Updated title.
        summary: Updated summary.
        folder_id: Destination Storage folder UUID.
        kanban_column_id: Destination Kanban column UUID.
        tag_names: Replacement list of tag names.
        color: Accent color preset or `#RRGGBB`.
        source_published_at: ISO-8601 timestamp of source publication.

    Returns:
        dict[str, Any]: Updated StorageSource details.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        pid = UUID(project_id)
        tag_ids = await _resolve_tag_ids_by_names(session, pid, tag_names)
        pub_dt = datetime.fromisoformat(source_published_at) if source_published_at else None
        detail = await StorageService(session).update_source(
            actor,
            pid,
            UUID(source_id),
            StorageSourceUpdateRequest(
                title=title,
                summary=summary,
                folder_id=UUID(folder_id) if folder_id else None,
                kanban_column_id=UUID(kanban_column_id) if kanban_column_id else None,
                tag_ids=tag_ids,
                color=color,
                source_published_at=pub_dt,
            ),
        )
        return detail.model_dump(mode="json")

    return await _run_tool(_impl)


# ==============================================================================
# Group 3: Knowledge Authoring (mcp:write)
# ==============================================================================


@mcp_server.tool()
async def create_article(
    project_id: str,
    title: str,
    content_markdown: str,
    folder_id: str | None = None,
    summary: str | None = None,
    color: str | None = None,
    tag_names: list[str] | None = None,
) -> dict[str, Any]:
    """Create a Markdown article, validate wiki/source links, and sync Graph.

    Args:
        project_id: Project UUID.
        title: Article title.
        content_markdown: Full Markdown body.
        folder_id: Optional Articles folder UUID.
        summary: Optional short summary.
        color: Optional accent color preset or `#RRGGBB`.
        tag_names: Optional tag names (auto-created if missing).

    Returns:
        dict[str, Any]: Created article with `version=1`, `resolved_links`, and `warnings`.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        pid = UUID(project_id)
        tag_ids = await _resolve_tag_ids_by_names(session, pid, tag_names) or []
        detail = await ArticleService(session).create_article(
            actor,
            pid,
            ArticleCreateRequest(
                title=title,
                content_markdown=content_markdown,
                folder_id=UUID(folder_id) if folder_id else None,
                summary=summary,
                color=color,
                tag_ids=tag_ids,
            ),
        )
        warnings = [
            f"{lnk.target_type}:{lnk.raw_target_id} is {lnk.status}"
            for lnk in detail.resolved_links
            if lnk.status != "valid"
        ]
        data = detail.model_dump(mode="json")
        data["warnings"] = warnings
        return data

    return await _run_tool(_impl)


@mcp_server.tool()
async def update_article(
    project_id: str,
    article_id: str,
    change_summary: str,
    title: str | None = None,
    content_markdown: str | None = None,
    append_markdown: str | None = None,
    folder_id: str | None = None,
    color: str | None = None,
    tag_names: list[str] | None = None,
    expected_version: int | None = None,
) -> dict[str, Any]:
    """Update an article with optimistic lock (`expected_version`) and automatic revision snapshot.

    Args:
        project_id: Project UUID.
        article_id: Article UUID.
        change_summary: Concise description saved in `article_revisions`.
        title: Optional updated title.
        content_markdown: Full Markdown replacement (mutually exclusive with `append_markdown`).
        append_markdown: Optional Markdown block appended to existing content.
        folder_id: Optional new Articles folder UUID.
        color: Optional accent color.
        tag_names: Optional replacement tag names.
        expected_version: Optional version number enforcing optimistic concurrency control.

    Returns:
        dict[str, Any]: Updated article with incremented `version` and `resolved_links`.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        pid = UUID(project_id)
        aid = UUID(article_id)
        svc = ArticleService(session)

        final_content = content_markdown
        if append_markdown is not None:
            current = await svc.get_article(actor, pid, aid)
            final_content = f"{current.content_markdown.rstrip()}\n\n{append_markdown.lstrip()}"

        tag_ids = await _resolve_tag_ids_by_names(session, pid, tag_names)
        detail = await svc.update_article(
            actor,
            pid,
            aid,
            ArticleUpdateRequest(
                title=title,
                content_markdown=final_content,
                folder_id=UUID(folder_id) if folder_id else None,
                color=color,
                tag_ids=tag_ids,
                create_revision=True,
                change_summary=change_summary,
                expected_version=expected_version,
            ),
        )
        return detail.model_dump(mode="json")

    return await _run_tool(_impl)


@mcp_server.tool()
async def append_source_citation(
    project_id: str,
    article_id: str,
    source_id: str,
    excerpt: str,
    section_heading: str | None = None,
    change_summary: str | None = None,
) -> dict[str, Any]:
    """Append a Storage source excerpt + Markdown footnote `[^N]` into an existing article.

    Args:
        project_id: Project UUID.
        article_id: Target Article UUID.
        source_id: Cited StorageSource UUID.
        excerpt: Quoted or synthesized excerpt from the source.
        section_heading: Optional Markdown heading inserted above the citation.
        change_summary: Optional revision summary.

    Returns:
        dict[str, Any]: Created `footnote_key` and updated article payload.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        pid = UUID(project_id)
        aid = UUID(article_id)
        sid = UUID(source_id)
        art_svc = ArticleService(session)
        storage_svc = StorageService(session)

        current = await art_svc.get_article(actor, pid, aid)
        next_idx = len(current.footnotes) + 1
        citation = await storage_svc.build_citation(
            actor, pid, sid, CitationRequest(excerpt=excerpt, next_footnote_index=next_idx)
        )

        addition = (
            f"### {section_heading.strip()}\n\n{citation.inline_markdown}"
            if section_heading
            else citation.inline_markdown
        )
        new_body = (
            f"{current.content_markdown.rstrip()}\n\n{addition}\n\n{citation.footnote_definition}"
        )
        updated = await art_svc.update_article(
            actor,
            pid,
            aid,
            ArticleUpdateRequest(
                content_markdown=new_body,
                create_revision=True,
                change_summary=change_summary or f"Cited source [^{citation.footnote_key}]",
                expected_version=current.version,
            ),
        )
        return {
            "footnote_key": citation.footnote_key,
            "article": updated.model_dump(mode="json"),
        }

    return await _run_tool(_impl)


# ==============================================================================
# Group 4: Visual Board Curation (mcp:write)
# ==============================================================================


@mcp_server.tool()
async def create_board(
    project_id: str,
    name: str,
    folder_id: str | None = None,
    description: str | None = None,
    color: str | None = None,
) -> dict[str, Any]:
    """Create a Visual Knowledge Board in a project folder.

    Args:
        project_id: Project UUID.
        name: Board display name.
        folder_id: Optional Boards folder UUID.
        description: Optional description.
        color: Optional accent color.

    Returns:
        dict[str, Any]: Created BoardDetailResponse.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        board = await BoardService(session).create_board(
            actor,
            UUID(project_id),
            BoardCreateRequest(
                name=name,
                folder_id=UUID(folder_id) if folder_id else None,
                description=description,
                color=color,
            ),
        )
        return board.model_dump(mode="json")

    return await _run_tool(_impl)


@mcp_server.tool()
async def add_board_nodes(
    project_id: str,
    board_id: str,
    nodes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Add Article, Storage Source, Sticky Note, or Group nodes onto a Visual Board.

    Args:
        project_id: Project UUID.
        board_id: Board UUID.
        nodes: Node dicts (`node_type`, `article_id?`, `source_id?`, `title?`,
            `content_markdown?`, `color?`, `pos_x?`, `pos_y?`).

    Returns:
        dict[str, Any]: Updated Board state including computed `auto_edges`.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        parsed_nodes = [BoardNodeCreateItem.model_validate(n) for n in nodes]
        detail = await BoardService(session).add_nodes(
            actor,
            UUID(project_id),
            UUID(board_id),
            BoardNodesAddRequest(nodes=parsed_nodes),
        )
        return detail.model_dump(mode="json")

    return await _run_tool(_impl)


@mcp_server.tool()
async def upsert_board_edge(
    project_id: str,
    board_id: str,
    source_node_id: str,
    target_node_id: str,
    edge_kind: Literal["manual", "auto_override"] = "manual",
    label: str | None = None,
    note_markdown: str | None = None,
    color: str | None = None,
    line_style: Literal["solid", "dashed", "dotted"] = "dashed",
    arrow_type: Literal["end", "both", "none"] = "end",
    is_hidden: bool = False,
) -> dict[str, Any]:
    """Create a Manual-Edge with note on a Board or annotate/hide an Auto-Edge.

    Args:
        project_id: Project UUID.
        board_id: Board UUID.
        source_node_id: Origin BoardNode UUID.
        target_node_id: Destination BoardNode UUID.
        edge_kind: `'manual'` or `'auto_override'`.
        label: Short label shown on the edge.
        note_markdown: Detailed Markdown note attached to the edge.
        color: Accent color preset or `#RRGGBB`.
        line_style: `'solid'`, `'dashed'`, or `'dotted'`.
        arrow_type: `'end'`, `'both'`, or `'none'`.
        is_hidden: Set True on `auto_override` to hide an auto-edge on this Board.

    Returns:
        dict[str, Any]: Created or updated BoardEdgeResponse.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        svc = BoardService(session)
        pid, bid = UUID(project_id), UUID(board_id)
        sn_id, tn_id = UUID(source_node_id), UUID(target_node_id)
        if edge_kind == "auto_override":
            edge = await svc.upsert_or_update_edge(
                actor,
                pid,
                bid,
                f"auto:{sn_id}:{tn_id}",
                BoardEdgeUpdateRequest(
                    edge_kind="auto_override",
                    source_node_id=sn_id,
                    target_node_id=tn_id,
                    label=label,
                    note_markdown=note_markdown,
                    color=color,
                    line_style=line_style,
                    arrow_type=arrow_type,
                    is_hidden=is_hidden,
                ),
            )
        else:
            edge = await svc.create_manual_edge(
                actor,
                pid,
                bid,
                BoardEdgeCreateRequest(
                    source_node_id=sn_id,
                    target_node_id=tn_id,
                    label=label,
                    note_markdown=note_markdown,
                    color=color,
                    line_style=line_style,
                    arrow_type=arrow_type,
                ),
            )
        return edge.model_dump(mode="json")

    return await _run_tool(_impl)


@mcp_server.tool()
async def remove_board_node(project_id: str, board_id: str, node_id: str) -> dict[str, Any]:
    """Remove a node from a Visual Board without deleting the underlying article or source.

    Args:
        project_id: Project UUID.
        board_id: Board UUID.
        node_id: BoardNode UUID to remove.

    Returns:
        dict[str, Any]: Confirmation containing `removed_node_id`.
    """

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        await BoardService(session).remove_node(
            actor, UUID(project_id), UUID(board_id), UUID(node_id)
        )
        return {"removed_node_id": node_id}

    return await _run_tool(_impl)


# ==============================================================================
# Read-only MCP Resources
# ==============================================================================


@mcp_server.resource("kh://projects")
async def resource_projects() -> str:
    """List accessible projects as JSON resource."""
    import json

    res = await list_projects(include_archived=False)
    return json.dumps(res, indent=2)


@mcp_server.resource("kh://projects/{project_id}/overview")
async def resource_project_overview(project_id: str) -> str:
    """Read project overview as JSON resource."""
    import json

    async def _impl(session: AsyncSession, actor: ActorContext) -> Any:
        ov = await ProjectService(session).get_overview(actor, UUID(project_id))
        return ov.model_dump(mode="json")

    return json.dumps(await _run_tool(_impl), indent=2)


@mcp_server.resource("kh://projects/{project_id}/articles/{article_id}")
async def resource_article(project_id: str, article_id: str) -> str:
    """Read article Markdown, footnotes, and backlinks as JSON resource."""
    import json

    return json.dumps(await get_article(project_id, article_id), indent=2)


@mcp_server.resource("kh://projects/{project_id}/sources/{source_id}")
async def resource_source(project_id: str, source_id: str) -> str:
    """Read Storage source Markdown and crawl artifacts as JSON resource."""
    import json

    return json.dumps(await get_source(project_id, source_id), indent=2)


def build_mcp_asgi_app() -> Any:
    """Build the stateless Streamable HTTP ASGI app for mounting at `/mcp`."""
    return mcp_server.streamable_http_app(
        streamable_http_path="/",
        json_response=True,
        stateless_http=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
