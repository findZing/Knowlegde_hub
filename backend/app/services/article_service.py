"""Article CRUD, cross-project reference resolution, Obsidian graph, revisions, and media."""

import asyncio
import io
from collections import deque
from pathlib import Path
from typing import Literal
from uuid import UUID

from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import (
    ConflictError,
    FileTooLargeError,
    NotFoundError,
    UnsupportedMediaTypeError,
    ValidationError,
)
from app.core.security import validate_color_value
from app.models.article import Article, ArticleLink, ArticleRevision
from app.models.project import MediaAsset
from app.models.storage import StorageSource
from app.repositories.article_repo import ArticleRepository
from app.repositories.folder_repo import FolderRepository
from app.repositories.project_repo import ProjectRepository
from app.repositories.user_repo import UserRepository
from app.schemas.article import (
    ArticleCreateRequest,
    ArticleDetailResponse,
    ArticleRevisionDetailResponse,
    ArticleRevisionResponse,
    ArticleSummaryResponse,
    ArticleUpdateRequest,
    BacklinkResponse,
    FootnoteResponse,
    MediaAssetResponse,
    ResolvedLinkResponse,
)
from app.schemas.common import ActorContext, ActorSummary, PaginatedResponse, TagSummary
from app.schemas.project import GraphEdgeDTO, GraphNodeDTO, GraphPayloadResponse
from app.services.file_storage_service import get_file_storage
from app.services.markdown_parser import ParsedFootnoteDef, parse_markdown_references
from app.services.project_service import ProjectService, actor_to_summary
from app.services.sse_bus import get_sse_bus


class ArticleService:
    """Manage Markdown articles, wiki-links, footnotes, Knowledge Graph, revisions, and media."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = ArticleRepository(session)
        self.project_repo = ProjectRepository(session)
        self.folder_repo = FolderRepository(session)
        self.user_repo = UserRepository(session)
        self.project_svc = ProjectService(session)

    def _to_summary(self, art: Article) -> ArticleSummaryResponse:
        """Map Article ORM entity to summary DTO."""
        return ArticleSummaryResponse(
            id=art.id,
            project_id=art.project_id,
            folder_id=art.folder_id,
            title=art.title,
            summary=art.summary,
            color=art.color,
            icon=art.icon,
            is_pinned=art.is_pinned,
            sort_order=art.sort_order,
            version=art.version,
            tags=[TagSummary(id=t.id, name=t.name, color=t.color) for t in art.tags],
            created_at=art.created_at,
            updated_at=art.updated_at,
        )

    async def _sync_outgoing_links(self, article: Article) -> list[ParsedFootnoteDef]:
        """Parse Markdown links/footnotes and persist refreshed `ArticleLink` rows."""
        parsed_refs, footnotes = parse_markdown_references(article.content_markdown)

        article_ids = [r.target_id for r in parsed_refs if r.target_type == "article"]
        source_ids = [r.target_id for r in parsed_refs if r.target_type == "source"]

        target_articles: dict[UUID, Article] = {}
        if article_ids:
            rows = (
                await self.session.scalars(select(Article).where(Article.id.in_(article_ids)))
            ).all()
            target_articles = {a.id: a for a in rows}

        target_sources: dict[UUID, StorageSource] = {}
        if source_ids:
            rows_s = (
                await self.session.scalars(
                    select(StorageSource).where(StorageSource.id.in_(source_ids))
                )
            ).all()
            target_sources = {s.id: s for s in rows_s}

        new_links: list[ArticleLink] = []
        for ref in parsed_refs:
            if ref.target_type == "article":
                tgt_art = target_articles.get(ref.target_id)
                new_links.append(
                    ArticleLink(
                        source_article_id=article.id,
                        source_project_id=article.project_id,
                        target_type="article",
                        target_article_id=tgt_art.id if tgt_art else None,
                        target_project_id=tgt_art.project_id if tgt_art else None,
                        raw_target_id=ref.target_id,
                        display_label=ref.display_label,
                        link_kind=ref.link_kind,
                        footnote_key=ref.footnote_key,
                    )
                )
            else:
                tgt_src = target_sources.get(ref.target_id)
                new_links.append(
                    ArticleLink(
                        source_article_id=article.id,
                        source_project_id=article.project_id,
                        target_type="source",
                        target_source_id=tgt_src.id if tgt_src else None,
                        target_project_id=tgt_src.project_id if tgt_src else None,
                        raw_target_id=ref.target_id,
                        display_label=ref.display_label,
                        link_kind=ref.link_kind,
                        footnote_key=ref.footnote_key,
                    )
                )

        await self.repo.replace_outgoing_links(article.id, new_links)
        return footnotes

    async def _resolve_article_links_and_footnotes(
        self,
        actor: ActorContext,
        article: Article,
    ) -> tuple[list[ResolvedLinkResponse], list[FootnoteResponse]]:
        """Resolve outgoing links (`valid`/`broken`/`restricted`) for the current viewer."""
        accessible_pids = set(await self.project_repo.list_accessible_project_ids(actor))
        outgoing = await self.repo.list_outgoing_links(article.id)
        _, parsed_footnotes = parse_markdown_references(article.content_markdown)

        art_ids = [
            lnk.target_article_id
            for lnk in outgoing
            if lnk.target_type == "article" and lnk.target_article_id is not None
        ]
        src_ids = [
            lnk.target_source_id
            for lnk in outgoing
            if lnk.target_type == "source" and lnk.target_source_id is not None
        ]
        for fn in parsed_footnotes:
            if fn.source_id is not None:
                src_ids.append(fn.source_id)

        articles_map: dict[UUID, Article] = {}
        if art_ids:
            for a in (
                await self.session.scalars(select(Article).where(Article.id.in_(art_ids)))
            ).all():
                articles_map[a.id] = a

        sources_map: dict[UUID, StorageSource] = {}
        if src_ids:
            for s in (
                await self.session.scalars(
                    select(StorageSource).where(StorageSource.id.in_(src_ids))
                )
            ).all():
                sources_map[s.id] = s

        resolved: list[ResolvedLinkResponse] = []
        for lnk in outgoing:
            status: Literal["valid", "broken", "restricted"] = "broken"
            resolved_title: str | None = None
            resolved_color: str | None = None
            resolved_summary: str | None = None
            tgt_project_id = lnk.target_project_id
            is_cross = bool(tgt_project_id and tgt_project_id != article.project_id)

            if lnk.target_type == "article" and lnk.target_article_id in articles_map:
                tgt_art = articles_map[lnk.target_article_id]
                tgt_project_id = tgt_art.project_id
                is_cross = tgt_art.project_id != article.project_id
                if tgt_art.project_id in accessible_pids:
                    status = "valid"
                    resolved_title = tgt_art.title
                    resolved_color = tgt_art.color
                    resolved_summary = tgt_art.summary
                else:
                    status = "restricted"
            elif lnk.target_type == "source" and lnk.target_source_id in sources_map:
                tgt_src = sources_map[lnk.target_source_id]
                tgt_project_id = tgt_src.project_id
                is_cross = tgt_src.project_id != article.project_id
                if tgt_src.project_id in accessible_pids:
                    status = "valid"
                    resolved_title = tgt_src.title
                    resolved_color = tgt_src.color
                    resolved_summary = tgt_src.summary
                else:
                    status = "restricted"

            resolved.append(
                ResolvedLinkResponse(
                    target_type="source" if lnk.target_type == "source" else "article",
                    raw_target_id=lnk.raw_target_id,
                    display_label=(
                        "Restricted reference" if status == "restricted" else lnk.display_label
                    ),
                    link_kind="footnote" if lnk.link_kind == "footnote" else "wikilink",
                    footnote_key=lnk.footnote_key,
                    status=status,
                    target_project_id=tgt_project_id if status == "valid" else None,
                    is_cross_project=is_cross,
                    resolved_title=resolved_title,
                    resolved_color=resolved_color,
                    resolved_summary=resolved_summary,
                )
            )

        footnotes_resp: list[FootnoteResponse] = []
        for fn in parsed_footnotes:
            src_status: Literal["valid", "broken", "restricted"] | None = None
            src_title: str | None = None
            if fn.source_id is not None:
                fn_src = sources_map.get(fn.source_id)
                if fn_src is None:
                    src_status = "broken"
                elif fn_src.project_id in accessible_pids:
                    src_status = "valid"
                    src_title = fn_src.title
                else:
                    src_status = "restricted"
            footnotes_resp.append(
                FootnoteResponse(
                    key=fn.key,
                    raw_text=fn.raw_text,
                    source_id=fn.source_id,
                    source_title=src_title,
                    source_status=src_status,
                )
            )

        return resolved, footnotes_resp

    async def _resolve_actor_summary(
        self, user_id: UUID | None, bot_id: UUID | None
    ) -> ActorSummary | None:
        """Look up display info for the last editor of an article or revision."""
        if bot_id is not None:
            bot = await self.user_repo.get_bot_by_id(bot_id)
            if bot:
                return ActorSummary(
                    type="agent",
                    id=bot.id,
                    name=bot.display_name,
                    handle=bot.handle,
                    color=bot.color,
                )
            return ActorSummary(type="agent", id=bot_id, name="AI Agent")
        if user_id is not None:
            usr = await self.user_repo.get_by_id(user_id)
            if usr:
                return ActorSummary(
                    type="user", id=usr.id, name=usr.display_name, handle=usr.username
                )
            return ActorSummary(type="user", id=user_id, name="User")
        return None

    async def list_articles(
        self,
        actor: ActorContext,
        project_id: UUID,
        *,
        folder_filter: str | None = None,
        tag_ids: list[UUID] | None = None,
        query: str | None = None,
        pinned_only: bool = False,
        sort: str = "updated_at",
        limit: int = 50,
        offset: int = 0,
    ) -> PaginatedResponse[ArticleSummaryResponse]:
        """List articles in a project filtered by folder, tags, pinned flag, or query."""
        await self.project_svc.require_access(actor, project_id, min_role="viewer")
        items, total = await self.repo.list_articles(
            project_id,
            folder_filter=folder_filter,
            tag_ids=tag_ids,
            query=query,
            pinned_only=pinned_only,
            sort=sort,
            limit=limit,
            offset=offset,
        )
        return PaginatedResponse(
            items=[self._to_summary(a) for a in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def create_article(
        self, actor: ActorContext, project_id: UUID, payload: ArticleCreateRequest
    ) -> ArticleDetailResponse:
        """Create a Markdown article, sync `article_links`, and record Revision v1."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        if payload.folder_id is not None:
            folder = await self.folder_repo.get_by_id(project_id, payload.folder_id)
            if folder is None or folder.module != "articles":
                raise NotFoundError("Article folder not found.")

        tags = await self.project_repo.get_tags_by_ids(project_id, payload.tag_ids)
        summary = payload.summary
        if not summary and payload.content_markdown.strip():
            summary = payload.content_markdown.strip()[:280].replace("\n", " ")

        article = Article(
            project_id=project_id,
            folder_id=payload.folder_id,
            title=payload.title.strip(),
            content_markdown=payload.content_markdown,
            summary=summary,
            color=validate_color_value(payload.color),
            icon=payload.icon,
            version=1,
            tags=tags,
            created_by_user_id=actor.user_id,
            created_by_bot_id=actor.bot_id,
            updated_by_user_id=actor.user_id,
            updated_by_bot_id=actor.bot_id,
        )
        self.session.add(article)
        await self.session.flush()

        await self._sync_outgoing_links(article)
        self.session.add(
            ArticleRevision(
                article_id=article.id,
                version=1,
                title=article.title,
                content_markdown=article.content_markdown,
                change_summary="Initial version",
                actor_type=actor.actor_type,
                actor_user_id=actor.user_id,
                actor_bot_id=actor.bot_id,
            )
        )
        await self.project_svc.record_activity(
            project_id=project_id,
            actor=actor,
            action="article.created",
            entity_type="article",
            entity_id=article.id,
            entity_title=article.title,
        )
        await self.session.commit()

        await get_sse_bus().publish(
            project_id=project_id,
            event_name="article.created",
            entity_type="article",
            entity_id=article.id,
            actor=actor_to_summary(actor),
            extra={"version": article.version},
        )
        return await self.get_article(actor, project_id, article.id)

    async def get_article(
        self, actor: ActorContext, project_id: UUID, article_id: UUID
    ) -> ArticleDetailResponse:
        """Fetch an article with resolved outgoing links, backlinks, and footnotes."""
        await self.project_svc.require_access(actor, project_id, min_role="viewer")
        article = await self.repo.get_by_id(project_id, article_id)
        if article is None:
            raise NotFoundError("Article not found.")

        resolved_links, footnotes = await self._resolve_article_links_and_footnotes(actor, article)
        accessible_pids = await self.project_repo.list_accessible_project_ids(actor)
        backlink_rows = await self.repo.list_backlinks(article.id, accessible_pids)
        backlinks = [
            BacklinkResponse(
                source_article_id=src_art.id,
                source_project_id=src_art.project_id,
                title=src_art.title,
                color=src_art.color,
                is_cross_project=src_art.project_id != article.project_id,
                link_kind="footnote" if lnk.link_kind == "footnote" else "wikilink",
                footnote_key=lnk.footnote_key,
            )
            for lnk, src_art in backlink_rows
        ]

        last_editor = await self._resolve_actor_summary(
            article.updated_by_user_id, article.updated_by_bot_id
        )
        base = self._to_summary(article)
        return ArticleDetailResponse(
            **base.model_dump(),
            content_markdown=article.content_markdown,
            resolved_links=resolved_links,
            backlinks=backlinks,
            footnotes=footnotes,
            last_editor=last_editor,
        )

    async def update_article(
        self,
        actor: ActorContext,
        project_id: UUID,
        article_id: UUID,
        payload: ArticleUpdateRequest,
    ) -> ArticleDetailResponse:
        """Update an article, check `expected_version`, rebuild links, and record revision."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        article = await self.repo.get_by_id(project_id, article_id)
        if article is None:
            raise NotFoundError("Article not found.")

        if payload.expected_version is not None and payload.expected_version != article.version:
            raise ConflictError(
                f"Version conflict: expected {payload.expected_version}, "
                f"current is {article.version}.",
                details={"current_version": article.version},
            )

        content_or_title_changed = False
        if payload.title is not None and payload.title.strip() != article.title:
            article.title = payload.title.strip()
            content_or_title_changed = True
        if (
            payload.content_markdown is not None
            and payload.content_markdown != article.content_markdown
        ):
            article.content_markdown = payload.content_markdown
            content_or_title_changed = True
        if payload.summary is not None:
            article.summary = payload.summary
        elif content_or_title_changed and article.content_markdown.strip():
            article.summary = article.content_markdown.strip()[:280].replace("\n", " ")

        if payload.clear_folder:
            article.folder_id = None
        elif payload.folder_id is not None:
            folder = await self.folder_repo.get_by_id(project_id, payload.folder_id)
            if folder is None or folder.module != "articles":
                raise NotFoundError("Article folder not found.")
            article.folder_id = folder.id

        if payload.color is not None:
            article.color = validate_color_value(payload.color)
        if payload.icon is not None:
            article.icon = payload.icon
        if payload.is_pinned is not None:
            article.is_pinned = payload.is_pinned
        if payload.sort_order is not None:
            article.sort_order = payload.sort_order
        if payload.tag_ids is not None:
            article.tags = await self.project_repo.get_tags_by_ids(project_id, payload.tag_ids)

        article.updated_by_user_id = actor.user_id
        article.updated_by_bot_id = actor.bot_id

        if content_or_title_changed:
            await self._sync_outgoing_links(article)

        should_snapshot = payload.create_revision or (
            actor.actor_type == "agent" and content_or_title_changed
        )
        if should_snapshot:
            article.version += 1
            self.session.add(
                ArticleRevision(
                    article_id=article.id,
                    version=article.version,
                    title=article.title,
                    content_markdown=article.content_markdown,
                    change_summary=payload.change_summary
                    or ("Updated by AI Agent" if actor.actor_type == "agent" else "Saved revision"),
                    actor_type=actor.actor_type,
                    actor_user_id=actor.user_id,
                    actor_bot_id=actor.bot_id,
                )
            )

        await self.project_svc.record_activity(
            project_id=project_id,
            actor=actor,
            action="article.updated",
            entity_type="article",
            entity_id=article.id,
            entity_title=article.title,
            metadata={"version": article.version},
        )
        await self.session.commit()

        await get_sse_bus().publish(
            project_id=project_id,
            event_name="article.updated",
            entity_type="article",
            entity_id=article.id,
            actor=actor_to_summary(actor),
            extra={"version": article.version},
        )
        return await self.get_article(actor, project_id, article.id)

    async def delete_article(self, actor: ActorContext, project_id: UUID, article_id: UUID) -> None:
        """Delete an article (Board nodes and incoming links degrade gracefully via SET NULL)."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        article = await self.repo.get_by_id(project_id, article_id)
        if article is None:
            raise NotFoundError("Article not found.")

        await self.project_svc.record_activity(
            project_id=project_id,
            actor=actor,
            action="article.deleted",
            entity_type="article",
            entity_id=article.id,
            entity_title=article.title,
        )
        await self.session.delete(article)
        await self.session.commit()

        await get_sse_bus().publish(
            project_id=project_id,
            event_name="article.deleted",
            entity_type="article",
            entity_id=article_id,
            actor=actor_to_summary(actor),
        )

    # --- Revisions ---
    async def list_revisions(
        self, actor: ActorContext, project_id: UUID, article_id: UUID
    ) -> list[ArticleRevisionResponse]:
        """List historical revision snapshots for an article."""
        await self.project_svc.require_access(actor, project_id, min_role="viewer")
        article = await self.repo.get_by_id(project_id, article_id)
        if article is None:
            raise NotFoundError("Article not found.")
        revs = await self.repo.list_revisions(article.id)
        out: list[ArticleRevisionResponse] = []
        for r in revs:
            summary_actor = await self._resolve_actor_summary(r.actor_user_id, r.actor_bot_id)
            out.append(
                ArticleRevisionResponse(
                    id=r.id,
                    article_id=r.article_id,
                    version=r.version,
                    title=r.title,
                    change_summary=r.change_summary,
                    actor=summary_actor or ActorSummary(type="user", name="User"),
                    created_at=r.created_at,
                )
            )
        return out

    async def get_revision(
        self, actor: ActorContext, project_id: UUID, article_id: UUID, version: int
    ) -> ArticleRevisionDetailResponse:
        """Fetch full Markdown content for a specific article revision."""
        await self.project_svc.require_access(actor, project_id, min_role="viewer")
        article = await self.repo.get_by_id(project_id, article_id)
        if article is None:
            raise NotFoundError("Article not found.")
        rev = await self.repo.get_revision(article.id, version)
        if rev is None:
            raise NotFoundError("Article revision not found.")
        summary_actor = await self._resolve_actor_summary(rev.actor_user_id, rev.actor_bot_id)
        return ArticleRevisionDetailResponse(
            id=rev.id,
            article_id=rev.article_id,
            version=rev.version,
            title=rev.title,
            content_markdown=rev.content_markdown,
            change_summary=rev.change_summary,
            actor=summary_actor or ActorSummary(type="user", name="User"),
            created_at=rev.created_at,
        )

    async def restore_revision(
        self, actor: ActorContext, project_id: UUID, article_id: UUID, version: int
    ) -> ArticleDetailResponse:
        """Restore an article to a previous revision by creating a new revision snapshot."""
        rev = await self.get_revision(actor, project_id, article_id, version)
        return await self.update_article(
            actor,
            project_id,
            article_id,
            ArticleUpdateRequest(
                title=rev.title,
                content_markdown=rev.content_markdown,
                create_revision=True,
                change_summary=f"Restored from v{version}",
            ),
        )

    # --- Obsidian-style Local & Global Link Graphs ---
    async def get_local_graph(
        self,
        actor: ActorContext,
        project_id: UUID,
        article_id: UUID,
        *,
        depth: int = 1,
        include_sources: bool = True,
        include_cross_project: bool = True,
    ) -> GraphPayloadResponse:
        """Build Local Obsidian-style Link Graph around an article (1–3 hops)."""
        await self.project_svc.require_access(actor, project_id, min_role="viewer")
        root = await self.repo.get_by_id(project_id, article_id)
        if root is None:
            raise NotFoundError("Article not found.")

        max_depth = max(1, min(depth, 3))
        accessible_pids = set(await self.project_repo.list_accessible_project_ids(actor))

        nodes_map: dict[UUID, GraphNodeDTO] = {
            root.id: GraphNodeDTO(
                id=root.id,
                node_type="article",
                project_id=root.project_id,
                title=root.title,
                color=root.color,
            )
        }
        edges_map: dict[UUID, GraphEdgeDTO] = {}
        visited_articles: set[UUID] = {root.id}
        queue: deque[tuple[UUID, int]] = deque([(root.id, 0)])

        while queue:
            curr_id, curr_depth = queue.popleft()
            if curr_depth >= max_depth:
                continue

            # Outgoing links from curr_id + incoming backlinks to curr_id
            outgoing = await self.repo.list_outgoing_links(curr_id)
            incoming_pairs = await self.repo.list_backlinks(curr_id, list(accessible_pids))

            for lnk in outgoing:
                tgt_id = (
                    lnk.target_article_id if lnk.target_type == "article" else lnk.target_source_id
                )
                if tgt_id is None:
                    continue
                if lnk.target_type == "source" and not include_sources:
                    continue
                if lnk.target_project_id not in accessible_pids:
                    continue
                is_cross = lnk.target_project_id != project_id
                if is_cross and not include_cross_project:
                    continue

                if tgt_id not in nodes_map:
                    if lnk.target_type == "article":
                        tgt_art = await self.repo.get_by_id_any_project(tgt_id)
                        if tgt_art is None:
                            continue
                        nodes_map[tgt_id] = GraphNodeDTO(
                            id=tgt_art.id,
                            node_type="article",
                            project_id=tgt_art.project_id,
                            title=tgt_art.title,
                            color=tgt_art.color,
                            is_cross_project=is_cross,
                        )
                    else:
                        tgt_src = await self.session.get(StorageSource, tgt_id)
                        if tgt_src is None:
                            continue
                        nodes_map[tgt_id] = GraphNodeDTO(
                            id=tgt_src.id,
                            node_type="source",
                            project_id=tgt_src.project_id,
                            title=tgt_src.title,
                            color=tgt_src.color,
                            is_cross_project=is_cross,
                        )

                edges_map[lnk.id] = GraphEdgeDTO(
                    id=lnk.id,
                    source_id=curr_id,
                    target_id=tgt_id,
                    target_type="source" if lnk.target_type == "source" else "article",
                    link_kind="footnote" if lnk.link_kind == "footnote" else "wikilink",
                )
                if lnk.target_type == "article" and tgt_id not in visited_articles:
                    visited_articles.add(tgt_id)
                    queue.append((tgt_id, curr_depth + 1))

            for lnk, src_art in incoming_pairs:
                is_cross = src_art.project_id != project_id
                if is_cross and not include_cross_project:
                    continue
                if src_art.id not in nodes_map:
                    nodes_map[src_art.id] = GraphNodeDTO(
                        id=src_art.id,
                        node_type="article",
                        project_id=src_art.project_id,
                        title=src_art.title,
                        color=src_art.color,
                        is_cross_project=is_cross,
                    )
                edges_map[lnk.id] = GraphEdgeDTO(
                    id=lnk.id,
                    source_id=src_art.id,
                    target_id=curr_id,
                    target_type="article",
                    link_kind="footnote" if lnk.link_kind == "footnote" else "wikilink",
                )
                if src_art.id not in visited_articles:
                    visited_articles.add(src_art.id)
                    queue.append((src_art.id, curr_depth + 1))

        return self._finalize_graph(nodes_map, list(edges_map.values()))

    async def get_global_graph(
        self,
        actor: ActorContext,
        project_id: UUID,
        *,
        include_sources: bool = True,
        include_cross_project: bool = True,
        folder_id: UUID | None = None,
    ) -> GraphPayloadResponse:
        """Build Global Knowledge Graph for an entire project."""
        await self.project_svc.require_access(actor, project_id, min_role="viewer")
        accessible_pids = set(await self.project_repo.list_accessible_project_ids(actor))

        articles, _ = await self.repo.list_articles(
            project_id,
            folder_filter=str(folder_id) if folder_id else None,
            limit=500,
        )
        nodes_map: dict[UUID, GraphNodeDTO] = {
            a.id: GraphNodeDTO(
                id=a.id,
                node_type="article",
                project_id=a.project_id,
                title=a.title,
                color=a.color,
            )
            for a in articles
        }

        links = await self.repo.list_project_links(project_id)
        edges: list[GraphEdgeDTO] = []

        for lnk in links:
            if lnk.source_article_id not in nodes_map:
                continue
            tgt_id = lnk.target_article_id if lnk.target_type == "article" else lnk.target_source_id
            if tgt_id is None:
                continue
            if lnk.target_type == "source" and not include_sources:
                continue
            if lnk.target_project_id not in accessible_pids:
                continue
            is_cross = lnk.target_project_id != project_id
            if is_cross and not include_cross_project:
                continue

            if tgt_id not in nodes_map:
                if lnk.target_type == "article":
                    tgt_art = await self.repo.get_by_id_any_project(tgt_id)
                    if tgt_art is None:
                        continue
                    nodes_map[tgt_id] = GraphNodeDTO(
                        id=tgt_art.id,
                        node_type="article",
                        project_id=tgt_art.project_id,
                        title=tgt_art.title,
                        color=tgt_art.color,
                        is_cross_project=is_cross,
                    )
                else:
                    tgt_src = await self.session.get(StorageSource, tgt_id)
                    if tgt_src is None:
                        continue
                    nodes_map[tgt_id] = GraphNodeDTO(
                        id=tgt_src.id,
                        node_type="source",
                        project_id=tgt_src.project_id,
                        title=tgt_src.title,
                        color=tgt_src.color,
                        is_cross_project=is_cross,
                    )

            edges.append(
                GraphEdgeDTO(
                    id=lnk.id,
                    source_id=lnk.source_article_id,
                    target_id=tgt_id,
                    target_type="source" if lnk.target_type == "source" else "article",
                    link_kind="footnote" if lnk.link_kind == "footnote" else "wikilink",
                )
            )

        return self._finalize_graph(nodes_map, edges)

    def _finalize_graph(
        self, nodes_map: dict[UUID, GraphNodeDTO], edges: list[GraphEdgeDTO]
    ) -> GraphPayloadResponse:
        """Compute degree counts on each node and return GraphPayloadResponse."""
        degrees: dict[UUID, int] = {}
        for edge in edges:
            degrees[edge.source_id] = degrees.get(edge.source_id, 0) + 1
            degrees[edge.target_id] = degrees.get(edge.target_id, 0) + 1
        for nid, node in nodes_map.items():
            node.degree = degrees.get(nid, 0)
        return GraphPayloadResponse(nodes=list(nodes_map.values()), edges=edges)

    # --- Media Assets (Editor / Sticky Note Images) ---
    async def upload_media(
        self,
        actor: ActorContext,
        project_id: UUID,
        *,
        file_name: str,
        mime_type: str,
        content: bytes,
    ) -> MediaAssetResponse:
        """Upload an image asset for Markdown Editor or Visual Board Sticky Notes."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        settings = get_settings()
        if len(content) > settings.max_upload_size_bytes:
            raise FileTooLargeError(
                f"Image exceeds max upload limit of {settings.MAX_UPLOAD_SIZE_MB} MB."
            )
        ext = Path(file_name).suffix.lower().lstrip(".")
        allowed_media_exts = settings.allowed_media_extensions_set
        if ext not in allowed_media_exts:
            allowed_display = ", ".join(sorted(e.upper() for e in allowed_media_exts))
            raise UnsupportedMediaTypeError(
                f"Only {allowed_display} media files are allowed."
            )

        def _probe_dimensions() -> tuple[int | None, int | None]:
            try:
                with Image.open(io.BytesIO(content)) as img:
                    return int(img.width), int(img.height)
            except Exception as exc:
                raise ValidationError("Invalid image file.") from exc

        width, height = await asyncio.to_thread(_probe_dimensions)
        storage_key = await get_file_storage().save_bytes(content, subdir="media", extension=ext)

        asset = MediaAsset(
            project_id=project_id,
            storage_key=storage_key,
            file_name=Path(file_name).name[:255],
            mime_type=mime_type[:120],
            size_bytes=len(content),
            width=width,
            height=height,
            uploaded_by_user_id=actor.user_id,
            uploaded_by_bot_id=actor.bot_id,
        )
        self.session.add(asset)
        await self.session.commit()
        await self.session.refresh(asset)

        return MediaAssetResponse(
            id=asset.id,
            project_id=asset.project_id,
            file_name=asset.file_name,
            mime_type=asset.mime_type,
            size_bytes=asset.size_bytes,
            width=asset.width,
            height=asset.height,
            url=f"/api/v1/media/{asset.id}",
            created_at=asset.created_at,
        )

    async def get_media_bytes(self, actor: ActorContext, asset_id: UUID) -> tuple[bytes, str, str]:
        """Read image bytes after verifying caller has read access to the owning project."""
        asset = await self.repo.get_media_asset(asset_id)
        if asset is None:
            raise NotFoundError("Media asset not found.")
        await self.project_svc.require_access(actor, asset.project_id, min_role="viewer")
        data = await get_file_storage().read_bytes(asset.storage_key)
        return data, asset.file_name, asset.mime_type
