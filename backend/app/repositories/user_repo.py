"""User, refresh token, AI Agent Bot, and MCP token repository."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.auth import AgentBot, MCPToken, RefreshToken, User


class UserRepository:
    """Data-access methods for users, refresh tokens, agent bots, and MCP tokens."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: UUID) -> User | None:
        """Fetch a user by UUID."""
        return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        """Fetch a user by case-insensitive email."""
        stmt = select(User).where(func.lower(User.email) == email.strip().lower())
        return await self.session.scalar(stmt)

    async def get_by_username(self, username: str) -> User | None:
        """Fetch a user by case-insensitive username."""
        stmt = select(User).where(func.lower(User.username) == username.strip().lower())
        return await self.session.scalar(stmt)

    async def get_by_username_or_email(self, identifier: str) -> User | None:
        """Fetch a user matching either username or email."""
        cleaned = identifier.strip().lower()
        stmt = select(User).where(
            or_(func.lower(User.email) == cleaned, func.lower(User.username) == cleaned)
        )
        return await self.session.scalar(stmt)

    async def get_by_google_sub(self, google_sub: str) -> User | None:
        """Fetch a user by Google OAuth subject ID."""
        stmt = select(User).where(User.google_sub == google_sub)
        return await self.session.scalar(stmt)

    async def get_refresh_token_by_hash(self, token_hash: str) -> RefreshToken | None:
        """Fetch refresh token record by SHA-256 hash."""
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        return await self.session.scalar(stmt)

    async def list_bots_by_owner(self, owner_user_id: UUID) -> list[AgentBot]:
        """List AI Agent Bots owned by a user."""
        stmt = (
            select(AgentBot)
            .where(AgentBot.owner_user_id == owner_user_id)
            .order_by(AgentBot.created_at.desc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def get_bot_by_id(self, bot_id: UUID) -> AgentBot | None:
        """Fetch an AI Agent Bot by UUID."""
        return await self.session.get(AgentBot, bot_id)

    async def get_bot_by_handle(self, handle: str) -> AgentBot | None:
        """Fetch an AI Agent Bot by case-insensitive handle."""
        stmt = select(AgentBot).where(func.lower(AgentBot.handle) == handle.strip().lower())
        return await self.session.scalar(stmt)

    async def list_mcp_tokens_by_creator(self, user_id: UUID) -> list[MCPToken]:
        """List MCP tokens created by a user with scoped project IDs eager-loaded."""
        stmt = (
            select(MCPToken)
            .options(selectinload(MCPToken.scoped_projects))
            .where(MCPToken.created_by_user_id == user_id)
            .order_by(MCPToken.created_at.desc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def get_mcp_token_by_id(self, token_id: UUID) -> MCPToken | None:
        """Fetch an MCP token by UUID."""
        stmt = (
            select(MCPToken)
            .options(selectinload(MCPToken.scoped_projects))
            .where(MCPToken.id == token_id)
        )
        return await self.session.scalar(stmt)

    async def get_active_mcp_token_by_hash(self, token_hash: str) -> MCPToken | None:
        """Fetch an active, non-revoked, non-expired MCP token by SHA-256 hash."""
        now = datetime.now(UTC)
        stmt = (
            select(MCPToken)
            .options(selectinload(MCPToken.scoped_projects))
            .where(
                MCPToken.token_hash == token_hash,
                MCPToken.revoked_at.is_(None),
                or_(MCPToken.expires_at.is_(None), MCPToken.expires_at > now),
            )
        )
        return await self.session.scalar(stmt)
