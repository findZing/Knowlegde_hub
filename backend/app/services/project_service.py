"""Project, RBAC, membership, tag, activity log, and Overview service."""

import re
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.core.security import validate_color_value
from app.models.article import Article, ArticleLink
from app.models.project import ActivityLog, Project, ProjectMember, Tag
from app.models.storage import StorageKanbanColumn, StorageSource
from app.repositories.article_repo import ArticleRepository
from app.repositories.board_repo import BoardRepository
from app.repositories.project_repo import ProjectRepository
from app.repositories.storage_repo import StorageRepository
from app.repositories.user_repo import UserRepository
from app.schemas.common import ActorContext, ActorSummary
from app.schemas.project import (
    ActivityLogResponse,
    GraphEdgeDTO,
    GraphNodeDTO,
    GraphPayloadResponse,
    OverviewItemSummary,
    ProjectCounts,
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
from app.services.sse_bus import get_sse_bus

ROLE_RANK: dict[str, int] = {
    "viewer": 1,
    "editor": 2,
    "agent": 2,
    "owner": 3,
}

DEFAULT_KANBAN_COLUMNS: tuple[tuple[str, str, str, bool], ...] = (
    ("Inbox", "inbox", "neutral", True),
    ("Reading", "reading", "blue", False),
    ("Processed", "processed", "emerald", False),
    ("Archived", "archived", "slate", False),
)


def _slugify(value: str) -> str:
    """Convert arbitrary project title into a URL-safe slug."""
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "project"


def actor_to_summary(actor: ActorContext) -> ActorSummary:
    """Build ActorSummary from an ActorContext."""
    return ActorSummary(
        type=actor.actor_type,
        id=actor.bot_id if actor.actor_type == "agent" else actor.user_id,
        name=actor.display_name or actor.handle or "System",
        handle=actor.handle,
    )


class ProjectService:
    """Business logic for projects, RBAC guards, members, tags, and Overview aggregation."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = ProjectRepository(session)
        self.user_repo = UserRepository(session)
        self.storage_repo = StorageRepository(session)
        self.article_repo = ArticleRepository(session)
        self.board_repo = BoardRepository(session)

    async def require_access(
        self,
        actor: ActorContext,
        project_id: UUID,
        *,
        min_role: Literal["viewer", "editor", "owner"] = "viewer",
    ) -> tuple[Project, ProjectMember]:
        """Verify project existence, MCP token scope, and RBAC permission level.

        Args:
            actor: Current human user or MCP AI Agent context.
            project_id: Target project UUID.
            min_role: Minimum required role (`viewer`, `editor`, or `owner`).

        Returns:
            tuple[Project, ProjectMember]: Authorized project and membership record.

        Raises:
            NotFoundError: If project does not exist or actor is not a member.
            ForbiddenError: If actor's role or MCP scope is insufficient.
        """
        project = await self.repo.get_by_id(project_id)
        if project is None:
            raise NotFoundError("Project not found.")

        if (
            actor.project_scope_mode == "selected"
            and actor.allowed_project_ids is not None
            and project_id not in actor.allowed_project_ids
        ):
            raise ForbiddenError("MCP token does not have access to this project.")

        if min_role != "viewer" and actor.scopes and "mcp:write" not in actor.scopes:
            raise ForbiddenError("MCP token lacks 'mcp:write' scope.")
        if actor.scopes and "mcp:read" not in actor.scopes and "mcp:write" not in actor.scopes:
            raise ForbiddenError("MCP token lacks read scope.")

        membership = await self.repo.get_membership(project_id, actor)
        if membership is None:
            raise NotFoundError("Project not found.")

        if ROLE_RANK.get(membership.role, 0) < ROLE_RANK[min_role]:
            raise ForbiddenError("You do not have permission to perform this action.")

        return project, membership

    async def record_activity(
        self,
        *,
        project_id: UUID,
        actor: ActorContext,
        action: str,
        entity_type: str,
        entity_id: UUID,
        entity_title: str,
        metadata: dict[str, Any] | None = None,
    ) -> ActivityLog:
        """Persist an ActivityLog row (caller commits transaction)."""
        entry = ActivityLog(
            project_id=project_id,
            actor_type=actor.actor_type,
            actor_user_id=actor.user_id,
            actor_bot_id=actor.bot_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            entity_title=entity_title[:255],
            metadata_json=metadata or {},
        )
        self.session.add(entry)
        return entry

    def _to_project_response(
        self, project: Project, member: ProjectMember, counts: ProjectCounts
    ) -> ProjectResponse:
        """Convert ORM entities into ProjectResponse."""
        return ProjectResponse(
            id=project.id,
            owner_id=project.owner_id,
            name=project.name,
            slug=project.slug,
            description=project.description,
            color=project.color,
            icon=project.icon,
            is_archived=project.is_archived,
            role=member.role,
            is_starred=member.is_starred,
            last_opened_at=member.last_opened_at,
            counts=counts,
            created_at=project.created_at,
            updated_at=project.updated_at,
        )

    async def list_projects(
        self,
        actor: ActorContext,
        *,
        filter_mode: str = "all",
        query: str | None = None,
        sort: str = "last_opened",
    ) -> list[ProjectResponse]:
        """List accessible projects with counts and sorting."""
        pairs = await self.repo.list_projects_for_actor(actor, filter_mode=filter_mode, query=query)
        counts_map = await self.repo.get_counts_map([p.id for p, _ in pairs])
        items = [
            self._to_project_response(proj, mem, counts_map.get(proj.id, ProjectCounts()))
            for proj, mem in pairs
        ]
        if sort == "name":
            items.sort(key=lambda x: x.name.lower())
        elif sort == "updated":
            items.sort(key=lambda x: x.updated_at, reverse=True)
        else:
            items.sort(
                key=lambda x: (
                    1 if x.is_starred else 0,
                    x.last_opened_at.timestamp() if x.last_opened_at else 0.0,
                    x.updated_at.timestamp(),
                ),
                reverse=True,
            )
        return items

    async def create_project(
        self, actor: ActorContext, payload: ProjectCreateRequest
    ) -> ProjectResponse:
        """Create a new project, owner membership, and 4 default Storage Kanban columns."""
        if actor.user_id is None:
            raise ForbiddenError("Only human user accounts can create projects.")
        color = validate_color_value(payload.color) or "neutral"
        project = Project(
            owner_id=actor.user_id,
            name=payload.name.strip(),
            slug=_slugify(payload.name),
            description=payload.description,
            color=color,
            icon=payload.icon,
        )
        self.session.add(project)
        await self.session.flush()

        member = ProjectMember(
            project_id=project.id,
            user_id=actor.user_id,
            role="owner",
            last_opened_at=datetime.now(UTC),
        )
        self.session.add(member)

        for idx, (col_name, col_slug, col_color, is_default) in enumerate(DEFAULT_KANBAN_COLUMNS):
            self.session.add(
                StorageKanbanColumn(
                    project_id=project.id,
                    name=col_name,
                    slug=col_slug,
                    color=col_color,
                    sort_order=idx,
                    is_default=is_default,
                )
            )

        await self.record_activity(
            project_id=project.id,
            actor=actor,
            action="project.created",
            entity_type="project",
            entity_id=project.id,
            entity_title=project.name,
        )
        await self.session.commit()
        await self.session.refresh(project)
        await self.session.refresh(member)
        counts_map = await self.repo.get_counts_map([project.id])
        return self._to_project_response(project, member, counts_map[project.id])

    async def get_project(self, actor: ActorContext, project_id: UUID) -> ProjectResponse:
        """Fetch project detail and update caller's `last_opened_at` timestamp."""
        project, member = await self.require_access(actor, project_id, min_role="viewer")
        member.last_opened_at = datetime.now(UTC)
        await self.session.commit()
        counts_map = await self.repo.get_counts_map([project.id])
        return self._to_project_response(project, member, counts_map[project.id])

    async def update_project(
        self, actor: ActorContext, project_id: UUID, payload: ProjectUpdateRequest
    ) -> ProjectResponse:
        """Update project metadata (editor/owner) or personal star flag (any member)."""
        min_role: Literal["viewer", "editor"] = (
            "viewer"
            if (
                payload.is_starred is not None
                and payload.name is None
                and payload.description is None
                and payload.color is None
                and payload.icon is None
                and payload.is_archived is None
            )
            else "editor"
        )
        project, member = await self.require_access(actor, project_id, min_role=min_role)

        if payload.is_starred is not None:
            member.is_starred = payload.is_starred
        if payload.name is not None:
            project.name = payload.name.strip()
            project.slug = _slugify(project.name)
        if payload.description is not None:
            project.description = payload.description
        if payload.color is not None:
            project.color = validate_color_value(payload.color) or project.color
        if payload.icon is not None:
            project.icon = payload.icon
        if payload.is_archived is not None:
            project.is_archived = payload.is_archived

        await self.record_activity(
            project_id=project.id,
            actor=actor,
            action="project.updated",
            entity_type="project",
            entity_id=project.id,
            entity_title=project.name,
        )
        await self.session.commit()
        await self.session.refresh(project)
        await self.session.refresh(member)

        await get_sse_bus().publish(
            project_id=project.id,
            event_name="project.updated",
            entity_type="project",
            entity_id=project.id,
            actor=actor_to_summary(actor),
        )
        counts_map = await self.repo.get_counts_map([project.id])
        return self._to_project_response(project, member, counts_map[project.id])

    async def delete_project(self, actor: ActorContext, project_id: UUID) -> None:
        """Delete a project (owner only)."""
        project, _ = await self.require_access(actor, project_id, min_role="owner")
        await self.session.delete(project)
        await self.session.commit()

    # --- Members & Sharing ---
    def _to_member_response(self, member: ProjectMember) -> ProjectMemberResponse:
        """Map ProjectMember ORM record to ProjectMemberResponse."""
        if member.bot_id is not None and member.bot is not None:
            return ProjectMemberResponse(
                id=member.id,
                project_id=member.project_id,
                member_type="agent",
                bot_id=member.bot_id,
                role=member.role,
                username_or_handle=f"@{member.bot.handle}",
                display_name=member.bot.display_name,
                color=member.bot.color,
                created_at=member.created_at,
            )
        user = member.user
        return ProjectMemberResponse(
            id=member.id,
            project_id=member.project_id,
            member_type="user",
            user_id=member.user_id,
            role=member.role,
            username_or_handle=f"@{user.username}" if user else "@user",
            display_name=user.display_name if user else "User",
            email=user.email if user else None,
            created_at=member.created_at,
        )

    async def list_members(
        self, actor: ActorContext, project_id: UUID
    ) -> list[ProjectMemberResponse]:
        """List human members and AI Agent Bots attached to a project."""
        await self.require_access(actor, project_id, min_role="viewer")
        members = await self.repo.list_members(project_id)
        return [self._to_member_response(m) for m in members]

    async def add_member(
        self, actor: ActorContext, project_id: UUID, payload: ProjectMemberAddRequest
    ) -> ProjectMemberResponse:
        """Invite a user (`editor`/`viewer`) or attach an owned AI Agent Bot (`agent`)."""
        project, _ = await self.require_access(actor, project_id, min_role="owner")

        if payload.bot_id is not None:
            bot = await self.user_repo.get_bot_by_id(payload.bot_id)
            if bot is None or (actor.user_id is not None and bot.owner_user_id != actor.user_id):
                raise NotFoundError("AI Agent Bot not found.")
            existing = await self.repo.get_membership(
                project_id, ActorContext(actor_type="agent", bot_id=bot.id)
            )
            if existing is not None:
                raise ConflictError("AI Agent Bot is already attached to this project.")
            member = ProjectMember(project_id=project_id, bot_id=bot.id, role="agent")
            title = bot.display_name
        elif payload.username_or_email:
            if payload.role not in ("editor", "viewer"):
                raise ValidationError("Human members must have role 'editor' or 'viewer'.")
            target_user = await self.user_repo.get_by_username_or_email(payload.username_or_email)
            if target_user is None:
                raise NotFoundError("Target user not found.")
            existing = await self.repo.get_membership(
                project_id, ActorContext(actor_type="user", user_id=target_user.id)
            )
            if existing is not None:
                raise ConflictError("User is already a member of this project.")
            member = ProjectMember(project_id=project_id, user_id=target_user.id, role=payload.role)
            title = target_user.display_name
        else:
            raise ValidationError("Provide either 'username_or_email' or 'bot_id'.")

        self.session.add(member)
        await self.session.flush()
        await self.record_activity(
            project_id=project.id,
            actor=actor,
            action="member.added",
            entity_type="member",
            entity_id=member.id,
            entity_title=title,
            metadata={"role": member.role},
        )
        await self.session.commit()
        loaded = await self.repo.get_member_by_id(project_id, member.id)
        assert loaded is not None
        return self._to_member_response(loaded)

    async def update_member_role(
        self,
        actor: ActorContext,
        project_id: UUID,
        member_id: UUID,
        payload: ProjectMemberUpdateRequest,
    ) -> ProjectMemberResponse:
        """Update a human collaborator's role (`editor` <-> `viewer`)."""
        await self.require_access(actor, project_id, min_role="owner")
        member = await self.repo.get_member_by_id(project_id, member_id)
        if member is None:
            raise NotFoundError("Project member not found.")
        if member.role == "owner":
            raise ValidationError("Cannot downgrade the project owner.")
        if member.bot_id is not None:
            raise ValidationError("AI Agent Bot role is always 'agent'.")
        member.role = payload.role
        await self.session.commit()
        await self.session.refresh(member)
        return self._to_member_response(member)

    async def remove_member(self, actor: ActorContext, project_id: UUID, member_id: UUID) -> None:
        """Remove a collaborator or AI Agent Bot from the project."""
        await self.require_access(actor, project_id, min_role="owner")
        member = await self.repo.get_member_by_id(project_id, member_id)
        if member is None:
            raise NotFoundError("Project member not found.")
        if member.role == "owner":
            raise ValidationError("Cannot remove the project owner.")
        await self.session.delete(member)
        await self.session.commit()

    # --- Tags ---
    async def list_tags(self, actor: ActorContext, project_id: UUID) -> list[TagResponse]:
        """List all colored tags in a project."""
        await self.require_access(actor, project_id, min_role="viewer")
        tags = await self.repo.list_tags(project_id)
        return [
            TagResponse(
                id=t.id,
                project_id=t.project_id,
                name=t.name,
                color=t.color,
                created_at=t.created_at,
            )
            for t in tags
        ]

    async def create_tag(
        self, actor: ActorContext, project_id: UUID, payload: TagCreateRequest
    ) -> TagResponse:
        """Create a new colored tag in a project."""
        await self.require_access(actor, project_id, min_role="editor")
        if await self.repo.get_tag_by_name(project_id, payload.name):
            raise ConflictError(f"Tag '{payload.name}' already exists in this project.")
        tag = Tag(
            project_id=project_id,
            name=payload.name.strip(),
            color=validate_color_value(payload.color) or "neutral",
        )
        self.session.add(tag)
        await self.session.commit()
        await self.session.refresh(tag)
        return TagResponse(
            id=tag.id,
            project_id=tag.project_id,
            name=tag.name,
            color=tag.color,
            created_at=tag.created_at,
        )

    async def update_tag(
        self, actor: ActorContext, project_id: UUID, tag_id: UUID, payload: TagUpdateRequest
    ) -> TagResponse:
        """Rename or recolor a project tag."""
        await self.require_access(actor, project_id, min_role="editor")
        tag = await self.repo.get_tag_by_id(project_id, tag_id)
        if tag is None:
            raise NotFoundError("Tag not found.")
        if payload.name is not None:
            existing = await self.repo.get_tag_by_name(project_id, payload.name)
            if existing and existing.id != tag.id:
                raise ConflictError(f"Tag '{payload.name}' already exists.")
            tag.name = payload.name.strip()
        if payload.color is not None:
            tag.color = validate_color_value(payload.color) or tag.color
        await self.session.commit()
        await self.session.refresh(tag)
        return TagResponse(
            id=tag.id,
            project_id=tag.project_id,
            name=tag.name,
            color=tag.color,
            created_at=tag.created_at,
        )

    async def delete_tag(self, actor: ActorContext, project_id: UUID, tag_id: UUID) -> None:
        """Delete a tag from a project."""
        await self.require_access(actor, project_id, min_role="editor")
        tag = await self.repo.get_tag_by_id(project_id, tag_id)
        if tag is None:
            raise NotFoundError("Tag not found.")
        await self.session.delete(tag)
        await self.session.commit()

    # --- Overview ---
    async def get_overview(self, actor: ActorContext, project_id: UUID) -> ProjectOverviewResponse:
        """Build aggregated Overview payload (KPIs, members, pinned/recent, activities, graph)."""
        project, member = await self.require_access(actor, project_id, min_role="viewer")
        counts_map = await self.repo.get_counts_map([project_id])
        counts = counts_map[project_id]
        project_dto = self._to_project_response(project, member, counts)

        members = [self._to_member_response(m) for m in await self.repo.list_members(project_id)]
        activities_raw = await self.repo.list_recent_activities(project_id, limit=20)
        activities: list[ActivityLogResponse] = []
        for act in activities_raw:
            actor_name = "AI Agent" if act.actor_type == "agent" else "Member"
            if act.actor_bot_id is not None:
                bot = await self.user_repo.get_bot_by_id(act.actor_bot_id)
                if bot:
                    actor_name = f"@{bot.handle}"
            elif act.actor_user_id is not None:
                usr = await self.user_repo.get_by_id(act.actor_user_id)
                if usr:
                    actor_name = f"@{usr.username}"
            activities.append(
                ActivityLogResponse(
                    id=act.id,
                    project_id=act.project_id,
                    actor=ActorSummary(
                        type="agent" if act.actor_type == "agent" else "user",
                        id=act.actor_bot_id or act.actor_user_id,
                        name=actor_name,
                    ),
                    action=act.action,
                    entity_type=act.entity_type,
                    entity_id=act.entity_id,
                    entity_title=act.entity_title,
                    metadata=act.metadata_json,
                    created_at=act.created_at,
                )
            )

        sources, _ = await self.storage_repo.list_sources(project_id, limit=12)
        articles, _ = await self.article_repo.list_articles(project_id, limit=12)
        boards = await self.board_repo.list_boards(project_id)

        all_items: list[tuple[bool, OverviewItemSummary]] = []
        for s in sources:
            all_items.append(
                (
                    s.is_pinned,
                    OverviewItemSummary(
                        entity_type="source",
                        id=s.id,
                        title=s.title,
                        color=s.color,
                        subtitle=s.source_type.upper(),
                        updated_at=s.updated_at,
                    ),
                )
            )
        for a in articles:
            all_items.append(
                (
                    a.is_pinned,
                    OverviewItemSummary(
                        entity_type="article",
                        id=a.id,
                        title=a.title,
                        color=a.color,
                        subtitle=f"v{a.version}",
                        updated_at=a.updated_at,
                    ),
                )
            )
        for b in boards[:12]:
            all_items.append(
                (
                    b.is_pinned,
                    OverviewItemSummary(
                        entity_type="board",
                        id=b.id,
                        title=b.name,
                        color=b.color,
                        subtitle="Board",
                        updated_at=b.updated_at,
                    ),
                )
            )

        pinned_items = [item for is_pin, item in all_items if is_pin][:8]
        recent_items = sorted(
            [item for _, item in all_items], key=lambda x: x.updated_at, reverse=True
        )[:8]

        mini_graph = await self._build_mini_graph(project_id, articles, sources)

        return ProjectOverviewResponse(
            project=project_dto,
            counts=counts,
            members=members,
            pinned_items=pinned_items,
            recent_items=recent_items,
            recent_activities=activities,
            mini_graph=mini_graph,
        )

    async def _build_mini_graph(
        self,
        project_id: UUID,
        articles: list[Article],
        sources: list[StorageSource],
    ) -> GraphPayloadResponse:
        """Build a compact graph preview for the Overview tab."""
        links: list[ArticleLink] = await self.article_repo.list_project_links(project_id)
        article_map = {a.id: a for a in articles}
        source_map = {s.id: s for s in sources}

        nodes_map: dict[UUID, GraphNodeDTO] = {}
        edges: list[GraphEdgeDTO] = []
        degree_counts: dict[UUID, int] = {}

        for art in articles[:15]:
            nodes_map[art.id] = GraphNodeDTO(
                id=art.id,
                node_type="article",
                project_id=art.project_id,
                title=art.title,
                color=art.color,
            )

        for lnk in links:
            target_id = (
                lnk.target_article_id if lnk.target_type == "article" else lnk.target_source_id
            )
            if target_id is None:
                continue
            if lnk.source_article_id not in nodes_map and lnk.source_article_id in article_map:
                a = article_map[lnk.source_article_id]
                nodes_map[a.id] = GraphNodeDTO(
                    id=a.id,
                    node_type="article",
                    project_id=a.project_id,
                    title=a.title,
                    color=a.color,
                )
            if target_id not in nodes_map:
                if lnk.target_type == "source" and target_id in source_map:
                    s = source_map[target_id]
                    nodes_map[s.id] = GraphNodeDTO(
                        id=s.id,
                        node_type="source",
                        project_id=s.project_id,
                        title=s.title,
                        color=s.color,
                    )
                elif lnk.target_type == "article" and target_id in article_map:
                    a = article_map[target_id]
                    nodes_map[a.id] = GraphNodeDTO(
                        id=a.id,
                        node_type="article",
                        project_id=a.project_id,
                        title=a.title,
                        color=a.color,
                    )
            if lnk.source_article_id in nodes_map and target_id in nodes_map:
                edges.append(
                    GraphEdgeDTO(
                        id=lnk.id,
                        source_id=lnk.source_article_id,
                        target_id=target_id,
                        target_type="source" if lnk.target_type == "source" else "article",
                        link_kind="footnote" if lnk.link_kind == "footnote" else "wikilink",
                    )
                )
                degree_counts[lnk.source_article_id] = (
                    degree_counts.get(lnk.source_article_id, 0) + 1
                )
                degree_counts[target_id] = degree_counts.get(target_id, 0) + 1

        for nid, node in nodes_map.items():
            node.degree = degree_counts.get(nid, 0)

        return GraphPayloadResponse(nodes=list(nodes_map.values()), edges=edges)
