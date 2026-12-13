"""Project, membership, tag, and activity repository."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, selectinload

from app.models.article import Article, ArticleLink
from app.models.board import Board
from app.models.project import ActivityLog, Project, ProjectMember, Tag
from app.models.storage import StorageSource
from app.schemas.common import ActorContext
from app.schemas.project import ProjectCounts


class ProjectRepository:
    """Data-access methods for projects, memberships, tags, counts, and activity logs."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, project_id: UUID) -> Project | None:
        """Fetch a project by UUID."""
        return await self.session.get(Project, project_id)

    async def get_membership(self, project_id: UUID, actor: ActorContext) -> ProjectMember | None:
        """Return the ProjectMember record matching either `actor.user_id` or `actor.bot_id`."""
        if actor.bot_id is not None:
            stmt = select(ProjectMember).where(
                ProjectMember.project_id == project_id,
                ProjectMember.bot_id == actor.bot_id,
            )
            return await self.session.scalar(stmt)
        if actor.user_id is not None:
            stmt = select(ProjectMember).where(
                ProjectMember.project_id == project_id,
                ProjectMember.user_id == actor.user_id,
            )
            return await self.session.scalar(stmt)
        return None

    async def list_accessible_project_ids(self, actor: ActorContext) -> list[UUID]:
        """Return all project UUIDs the actor is a member of and permitted by MCP scope."""
        if actor.bot_id is not None:
            stmt = select(ProjectMember.project_id).where(ProjectMember.bot_id == actor.bot_id)
        elif actor.user_id is not None:
            stmt = select(ProjectMember.project_id).where(ProjectMember.user_id == actor.user_id)
        else:
            return []

        ids = list((await self.session.scalars(stmt)).all())
        if actor.project_scope_mode == "selected" and actor.allowed_project_ids is not None:
            return [pid for pid in ids if pid in actor.allowed_project_ids]
        return ids

    async def list_projects_for_actor(
        self,
        actor: ActorContext,
        *,
        filter_mode: str = "all",
        query: str | None = None,
    ) -> list[tuple[Project, ProjectMember]]:
        """List accessible `(Project, ProjectMember)` tuples with optional filter & search."""
        if actor.bot_id is not None:
            member_filter = ProjectMember.bot_id == actor.bot_id
        elif actor.user_id is not None:
            member_filter = ProjectMember.user_id == actor.user_id
        else:
            return []

        stmt = (
            select(Project, ProjectMember)
            .join(ProjectMember, ProjectMember.project_id == Project.id)
            .where(member_filter)
        )
        if actor.project_scope_mode == "selected" and actor.allowed_project_ids is not None:
            if not actor.allowed_project_ids:
                return []
            stmt = stmt.where(Project.id.in_(actor.allowed_project_ids))

        if filter_mode == "archived":
            stmt = stmt.where(Project.is_archived.is_(True))
        elif filter_mode == "starred":
            stmt = stmt.where(Project.is_archived.is_(False), ProjectMember.is_starred.is_(True))
        elif filter_mode == "owned" and actor.user_id is not None:
            stmt = stmt.where(Project.is_archived.is_(False), Project.owner_id == actor.user_id)
        elif filter_mode == "shared" and actor.user_id is not None:
            stmt = stmt.where(Project.is_archived.is_(False), Project.owner_id != actor.user_id)
        elif filter_mode == "all":
            stmt = stmt.where(Project.is_archived.is_(False))

        if query and query.strip():
            like_pattern = f"%{query.strip().lower()}%"
            stmt = stmt.where(
                func.lower(Project.name).like(like_pattern)
                | func.lower(func.coalesce(Project.description, "")).like(like_pattern)
            )

        rows = (await self.session.execute(stmt)).all()
        return [(row[0], row[1]) for row in rows]

    async def get_counts_map(self, project_ids: list[UUID]) -> dict[UUID, ProjectCounts]:
        """Compute entity counts for multiple projects in bulk (no N+1)."""
        if not project_ids:
            return {}
        counts: dict[UUID, ProjectCounts] = {pid: ProjectCounts() for pid in project_ids}

        async def _fill(_model: type, attr: str, col: InstrumentedAttribute[UUID]) -> None:
            stmt = select(col, func.count()).where(col.in_(project_ids)).group_by(col)
            for pid, cnt in (await self.session.execute(stmt)).all():
                setattr(counts[pid], attr, int(cnt))

        await _fill(StorageSource, "sources_count", StorageSource.project_id)
        await _fill(Article, "articles_count", Article.project_id)
        await _fill(Board, "boards_count", Board.project_id)
        await _fill(ArticleLink, "links_count", ArticleLink.source_project_id)
        await _fill(ProjectMember, "members_count", ProjectMember.project_id)
        return counts

    async def list_members(self, project_id: UUID) -> list[ProjectMember]:
        """List project members and attached AI bots with identities eager-loaded."""
        stmt = (
            select(ProjectMember)
            .options(selectinload(ProjectMember.user), selectinload(ProjectMember.bot))
            .where(ProjectMember.project_id == project_id)
            .order_by(ProjectMember.created_at.asc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def get_member_by_id(self, project_id: UUID, member_id: UUID) -> ProjectMember | None:
        """Fetch a single membership record inside a project."""
        stmt = (
            select(ProjectMember)
            .options(selectinload(ProjectMember.user), selectinload(ProjectMember.bot))
            .where(ProjectMember.project_id == project_id, ProjectMember.id == member_id)
        )
        return await self.session.scalar(stmt)

    async def list_tags(self, project_id: UUID) -> list[Tag]:
        """List all colored tags in a project."""
        stmt = select(Tag).where(Tag.project_id == project_id).order_by(Tag.name.asc())
        return list((await self.session.scalars(stmt)).all())

    async def get_tag_by_id(self, project_id: UUID, tag_id: UUID) -> Tag | None:
        """Fetch a tag by ID within a project."""
        stmt = select(Tag).where(Tag.project_id == project_id, Tag.id == tag_id)
        return await self.session.scalar(stmt)

    async def get_tags_by_ids(self, project_id: UUID, tag_ids: list[UUID]) -> list[Tag]:
        """Fetch multiple tags belonging to a project."""
        if not tag_ids:
            return []
        stmt = select(Tag).where(Tag.project_id == project_id, Tag.id.in_(tag_ids))
        return list((await self.session.scalars(stmt)).all())

    async def get_tag_by_name(self, project_id: UUID, name: str) -> Tag | None:
        """Fetch a tag by case-insensitive name within a project."""
        stmt = select(Tag).where(
            Tag.project_id == project_id,
            func.lower(Tag.name) == name.strip().lower(),
        )
        return await self.session.scalar(stmt)

    async def list_recent_activities(self, project_id: UUID, limit: int = 20) -> list[ActivityLog]:
        """Return recent activity logs for a project."""
        stmt = (
            select(ActivityLog)
            .where(ActivityLog.project_id == project_id)
            .order_by(ActivityLog.created_at.desc())
            .limit(limit)
        )
        return list((await self.session.scalars(stmt)).all())
