"""Authentication, Google OAuth, AI Agent Bot, and MCP Bearer Token services."""

import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal
from urllib.parse import urlencode
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
)
from app.core.security import (
    create_access_token,
    generate_mcp_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    validate_color_value,
    verify_password,
)
from app.models.auth import AgentBot, MCPToken, MCPTokenProject, RefreshToken, User
from app.models.project import ProjectMember
from app.repositories.user_repo import UserRepository
from app.schemas.auth import (
    AgentBotCreateRequest,
    AgentBotResponse,
    AgentBotUpdateRequest,
    AuthSessionResponse,
    MCPTokenCreatedResponse,
    MCPTokenCreateRequest,
    MCPTokenResponse,
    UserLoginRequest,
    UserProfileResponse,
    UserProfileUpdateRequest,
    UserRegisterRequest,
)
from app.schemas.common import ActorContext


def to_user_profile(user: User) -> UserProfileResponse:
    """Map User ORM entity to UserProfileResponse."""
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        username=user.username,
        display_name=user.display_name,
        avatar_url=user.avatar_url,
        locale=user.locale,
        theme=user.theme,
        is_active=user.is_active,
        created_at=user.created_at,
    )


def to_bot_response(bot: AgentBot) -> AgentBotResponse:
    """Map AgentBot ORM entity to AgentBotResponse."""
    return AgentBotResponse(
        id=bot.id,
        owner_user_id=bot.owner_user_id,
        handle=bot.handle,
        display_name=bot.display_name,
        description=bot.description,
        color=bot.color,
        is_active=bot.is_active,
        created_at=bot.created_at,
        updated_at=bot.updated_at,
    )


class AuthService:
    """Business logic for user authentication, bots, and MCP Bearer tokens."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = UserRepository(session)

    async def _issue_session(self, user: User) -> AuthSessionResponse:
        """Create access + refresh tokens and persist hashed refresh token."""
        settings = get_settings()
        raw_refresh = generate_refresh_token()
        refresh_record = RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            expires_at=datetime.now(UTC) + timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS),
        )
        self.session.add(refresh_record)
        await self.session.commit()

        access_token = create_access_token(user.id)
        return AuthSessionResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            expires_in_seconds=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=to_user_profile(user),
        )

    async def register(self, payload: UserRegisterRequest) -> AuthSessionResponse:
        """Register a new human user account and return an active session.

        Args:
            payload: Registration details.

        Returns:
            AuthSessionResponse: Access/refresh tokens and created user profile.

        Raises:
            ConflictError: If email or username is already registered.
        """
        if await self.repo.get_by_email(payload.email):
            raise ConflictError("Email is already registered.")
        if await self.repo.get_by_username(payload.username):
            raise ConflictError("Username is already taken.")

        user = User(
            email=payload.email.strip().lower(),
            username=payload.username.strip(),
            display_name=payload.display_name.strip(),
            password_hash=await hash_password(payload.password),
            locale=payload.locale,
            theme=payload.theme,
        )
        self.session.add(user)
        await self.session.flush()
        return await self._issue_session(user)

    async def login(self, payload: UserLoginRequest) -> AuthSessionResponse:
        """Authenticate a user via email/username and password.

        Args:
            payload: Login credentials.

        Returns:
            AuthSessionResponse: Issued token pair and user profile.

        Raises:
            UnauthorizedError: On unknown account, missing password, or wrong password.
        """
        user = await self.repo.get_by_username_or_email(payload.username_or_email)
        if user is None or not user.is_active or not user.password_hash:
            raise UnauthorizedError("Invalid credentials.")
        if not await verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid credentials.")
        return await self._issue_session(user)

    async def refresh(self, raw_refresh_token: str) -> AuthSessionResponse:
        """Rotate a valid refresh token and issue a fresh token pair.

        Args:
            raw_refresh_token: Previously issued refresh token.

        Returns:
            AuthSessionResponse: Newly rotated tokens and user profile.
        """
        token_record = await self.repo.get_refresh_token_by_hash(hash_token(raw_refresh_token))
        now = datetime.now(UTC)
        if token_record is None or token_record.revoked_at is not None:
            raise UnauthorizedError("Invalid or revoked refresh token.")
        expires_at = token_record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at <= now:
            raise UnauthorizedError("Refresh token has expired.")

        user = await self.repo.get_by_id(token_record.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("Account is inactive.")

        token_record.revoked_at = now
        return await self._issue_session(user)

    async def logout(self, raw_refresh_token: str) -> None:
        """Revoke the provided refresh token if it exists."""
        token_record = await self.repo.get_refresh_token_by_hash(hash_token(raw_refresh_token))
        if token_record is not None and token_record.revoked_at is None:
            token_record.revoked_at = datetime.now(UTC)
            await self.session.commit()

    def build_google_authorize_url(self, state: str | None = None) -> str:
        """Build Google OAuth 2.0 consent URL when enabled in `.env`.

        Raises:
            ValidationError: If Google OAuth is disabled or misconfigured.
        """
        settings = get_settings()
        if (
            not settings.GOOGLE_OAUTH_ENABLED
            or not settings.GOOGLE_CLIENT_ID
            or not settings.GOOGLE_CLIENT_SECRET
            or not settings.GOOGLE_OAUTH_AUTH_URL
        ):
            raise ValidationError("Google OAuth is not enabled on this server.")
        params = {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": "openid email profile",
            "access_type": "offline",
            "prompt": "select_account",
            "state": state or secrets.token_urlsafe(16),
        }
        return f"{settings.GOOGLE_OAUTH_AUTH_URL}?{urlencode(params)}"

    async def handle_google_callback(self, code: str) -> AuthSessionResponse:
        """Exchange Google OAuth authorization code and upsert the user session.

        Args:
            code: Authorization code returned by Google.

        Returns:
            AuthSessionResponse: Active Knowledge Hub session tokens.
        """
        settings = get_settings()
        if (
            not settings.GOOGLE_OAUTH_ENABLED
            or not settings.GOOGLE_CLIENT_ID
            or not settings.GOOGLE_CLIENT_SECRET
            or not settings.GOOGLE_OAUTH_TOKEN_URL
            or not settings.GOOGLE_OAUTH_USERINFO_URL
        ):
            raise ValidationError("Google OAuth is not enabled on this server.")

        async with httpx.AsyncClient(timeout=settings.OAUTH_HTTP_TIMEOUT_SECONDS) as client:
            token_resp = await client.post(
                settings.GOOGLE_OAUTH_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                    "grant_type": "authorization_code",
                },
            )
            if token_resp.status_code != 200:
                raise UnauthorizedError("Google OAuth token exchange failed.")
            access_tok = token_resp.json().get("access_token")
            if not access_tok:
                raise UnauthorizedError("Google OAuth response missing access_token.")

            userinfo_resp = await client.get(
                settings.GOOGLE_OAUTH_USERINFO_URL,
                headers={"Authorization": f"Bearer {access_tok}"},
            )
            if userinfo_resp.status_code != 200:
                raise UnauthorizedError("Unable to retrieve Google user profile.")
            info = userinfo_resp.json()

        google_sub = info.get("sub")
        email = (info.get("email") or "").strip().lower()
        if not google_sub or not email:
            raise UnauthorizedError("Google profile missing sub or email.")

        user = await self.repo.get_by_google_sub(google_sub)
        if user is None:
            user = await self.repo.get_by_email(email)
            if user is not None:
                user.google_sub = google_sub
                if not user.avatar_url and info.get("picture"):
                    user.avatar_url = info["picture"]
            else:
                base_username = (
                    "".join(
                        ch for ch in email.split("@")[0] if ch.isalnum() or ch in ("_", ".", "-")
                    )
                    or "user"
                )
                candidate = base_username[:56]
                suffix = 1
                while await self.repo.get_by_username(candidate):
                    candidate = f"{base_username[:50]}_{suffix}"
                    suffix += 1
                user = User(
                    email=email,
                    username=candidate,
                    display_name=info.get("name") or candidate,
                    avatar_url=info.get("picture"),
                    google_sub=google_sub,
                )
                self.session.add(user)
                await self.session.flush()

        return await self._issue_session(user)

    async def update_profile(
        self, user: User, payload: UserProfileUpdateRequest
    ) -> UserProfileResponse:
        """Update current user's display name, preferences, or password."""
        if payload.display_name is not None:
            user.display_name = payload.display_name.strip()
        if payload.avatar_url is not None:
            user.avatar_url = payload.avatar_url.strip() or None
        if payload.locale is not None:
            user.locale = payload.locale
        if payload.theme is not None:
            user.theme = payload.theme
        if payload.new_password is not None:
            if user.password_hash:
                if not payload.current_password or not await verify_password(
                    payload.current_password, user.password_hash
                ):
                    raise UnauthorizedError("Current password is incorrect.")
            user.password_hash = await hash_password(payload.new_password)

        await self.session.commit()
        await self.session.refresh(user)
        return to_user_profile(user)

    # --- AI Agent Bots ---
    async def list_bots(self, owner: User) -> list[AgentBotResponse]:
        """List AI Agent Bots owned by the current user."""
        bots = await self.repo.list_bots_by_owner(owner.id)
        return [to_bot_response(bot) for bot in bots]

    async def create_bot(self, owner: User, payload: AgentBotCreateRequest) -> AgentBotResponse:
        """Create a new AI Agent Bot owned by the user."""
        if await self.repo.get_bot_by_handle(payload.handle):
            raise ConflictError("AI Agent Bot handle is already in use.")
        color = validate_color_value(payload.color) or "neutral"
        bot = AgentBot(
            owner_user_id=owner.id,
            handle=payload.handle.strip(),
            display_name=payload.display_name.strip(),
            description=payload.description,
            color=color,
        )
        self.session.add(bot)
        await self.session.commit()
        await self.session.refresh(bot)
        return to_bot_response(bot)

    async def update_bot(
        self, owner: User, bot_id: UUID, payload: AgentBotUpdateRequest
    ) -> AgentBotResponse:
        """Update an AI Agent Bot owned by the user."""
        bot = await self.repo.get_bot_by_id(bot_id)
        if bot is None or bot.owner_user_id != owner.id:
            raise NotFoundError("AI Agent Bot not found.")
        if payload.display_name is not None:
            bot.display_name = payload.display_name.strip()
        if payload.description is not None:
            bot.description = payload.description
        if payload.color is not None:
            bot.color = validate_color_value(payload.color) or bot.color
        if payload.is_active is not None:
            bot.is_active = payload.is_active
        await self.session.commit()
        await self.session.refresh(bot)
        return to_bot_response(bot)

    async def delete_bot(self, owner: User, bot_id: UUID) -> None:
        """Delete an AI Agent Bot owned by the user."""
        bot = await self.repo.get_bot_by_id(bot_id)
        if bot is None or bot.owner_user_id != owner.id:
            raise NotFoundError("AI Agent Bot not found.")
        await self.session.delete(bot)
        await self.session.commit()

    # --- MCP Bearer Tokens ---
    async def _build_mcp_token_response(self, token: MCPToken) -> MCPTokenResponse:
        """Convert an MCPToken ORM record to response metadata."""
        acting_type: Literal["user", "agent"] = (
            "agent" if token.acting_bot_id is not None else "user"
        )
        acting_name = ""
        if token.acting_bot_id is not None:
            bot = await self.repo.get_bot_by_id(token.acting_bot_id)
            acting_name = f"@{bot.handle}" if bot else "AI Agent"
        elif token.acting_user_id is not None:
            usr = await self.repo.get_by_id(token.acting_user_id)
            acting_name = f"@{usr.username}" if usr else "User"

        return MCPTokenResponse(
            id=token.id,
            name=token.name,
            token_prefix=token.token_prefix,
            acting_type=acting_type,
            acting_user_id=token.acting_user_id,
            acting_bot_id=token.acting_bot_id,
            acting_name=acting_name,
            scopes=list(token.scopes),
            project_scope_mode=token.project_scope_mode,
            project_ids=[sp.project_id for sp in token.scoped_projects],
            expires_at=token.expires_at,
            last_used_at=token.last_used_at,
            revoked_at=token.revoked_at,
            created_at=token.created_at,
        )

    async def list_mcp_tokens(self, owner: User) -> list[MCPTokenResponse]:
        """List all MCP Bearer tokens created by the current user."""
        tokens = await self.repo.list_mcp_tokens_by_creator(owner.id)
        return [await self._build_mcp_token_response(tok) for tok in tokens]

    async def create_mcp_token(
        self, owner: User, payload: MCPTokenCreateRequest
    ) -> MCPTokenCreatedResponse:
        """Generate a new MCP Bearer token and return its plaintext value exactly once.

        Args:
            owner: Authenticated human user creating the token.
            payload: Scope, acting identity, and expiration settings.

        Returns:
            MCPTokenCreatedResponse: Token metadata plus one-time `raw_token`.
        """
        if not payload.scopes:
            raise ValidationError("At least one MCP scope (mcp:read or mcp:write) is required.")

        acting_user_id: UUID | None = None
        acting_bot_id: UUID | None = None
        if payload.acting_bot_id is not None:
            bot = await self.repo.get_bot_by_id(payload.acting_bot_id)
            if bot is None or bot.owner_user_id != owner.id:
                raise NotFoundError("Acting AI Agent Bot not found.")
            acting_bot_id = bot.id
        else:
            acting_user_id = owner.id

        if payload.project_scope_mode == "selected":
            if not payload.project_ids:
                raise ValidationError("Provide project_ids when project_scope_mode is 'selected'.")
            # Verify caller actually has access to selected projects
            stmt = select(ProjectMember.project_id).where(
                ProjectMember.user_id == owner.id,
                ProjectMember.project_id.in_(payload.project_ids),
            )
            accessible = set((await self.session.scalars(stmt)).all())
            missing = [str(pid) for pid in payload.project_ids if pid not in accessible]
            if missing:
                raise ForbiddenError(
                    "Cannot scope token to projects you are not a member of.",
                    details={"project_ids": missing},
                )

        settings = get_settings()
        exp_days = payload.expires_in_days or settings.MCP_DEFAULT_TOKEN_EXPIRE_DAYS
        expires_at = datetime.now(UTC) + timedelta(days=exp_days)

        raw_token, prefix, token_hash = generate_mcp_token()
        token = MCPToken(
            created_by_user_id=owner.id,
            acting_user_id=acting_user_id,
            acting_bot_id=acting_bot_id,
            name=payload.name.strip(),
            token_prefix=prefix,
            token_hash=token_hash,
            scopes=list(dict.fromkeys(payload.scopes)),
            project_scope_mode=payload.project_scope_mode,
            expires_at=expires_at,
        )
        self.session.add(token)
        await self.session.flush()

        if payload.project_scope_mode == "selected":
            for pid in dict.fromkeys(payload.project_ids):
                self.session.add(MCPTokenProject(mcp_token_id=token.id, project_id=pid))

        await self.session.commit()
        refreshed = await self.repo.get_mcp_token_by_id(token.id)
        assert refreshed is not None
        base = await self._build_mcp_token_response(refreshed)

        mcp_url = settings.MCP_PUBLIC_URL.rstrip("/")
        return MCPTokenCreatedResponse(
            **base.model_dump(),
            raw_token=raw_token,
            mcp_config_snippet={
                "mcpServers": {
                    settings.MCP_SERVER_NAME: {
                        "url": mcp_url,
                        "headers": {"Authorization": f"Bearer {raw_token}"},
                    }
                }
            },
        )

    async def revoke_mcp_token(self, owner: User, token_id: UUID) -> None:
        """Revoke an existing MCP Bearer token."""
        token = await self.repo.get_mcp_token_by_id(token_id)
        if token is None or token.created_by_user_id != owner.id:
            raise NotFoundError("MCP token not found.")
        if token.revoked_at is None:
            token.revoked_at = datetime.now(UTC)
            await self.session.commit()

    async def authenticate_mcp_token(self, raw_token: str) -> ActorContext:
        """Validate an incoming MCP Bearer token and resolve its ActorContext.

        Args:
            raw_token: Bearer token string from `/mcp` Authorization header.

        Returns:
            ActorContext: Resolved execution identity, scopes, and project restrictions.

        Raises:
            UnauthorizedError: If token is missing, invalid, expired, or revoked.
        """
        token = await self.repo.get_active_mcp_token_by_hash(hash_token(raw_token))
        if token is None:
            raise UnauthorizedError("Invalid, expired, or revoked MCP Bearer token.")

        display_name = "MCP Agent"
        handle = "mcp"
        if token.acting_bot_id is not None:
            bot = await self.repo.get_bot_by_id(token.acting_bot_id)
            if bot is None or not bot.is_active:
                raise UnauthorizedError("Acting AI Agent Bot is inactive.")
            actor_type: Literal["user", "agent"] = "agent"
            display_name = bot.display_name
            handle = bot.handle
        elif token.acting_user_id is not None:
            user = await self.repo.get_by_id(token.acting_user_id)
            if user is None or not user.is_active:
                raise UnauthorizedError("Acting user account is inactive.")
            actor_type = "user"
            display_name = user.display_name
            handle = user.username
        else:
            raise UnauthorizedError("MCP token has no valid acting identity.")

        token.last_used_at = datetime.now(UTC)
        await self.session.commit()

        allowed_ids: frozenset[UUID] | None = None
        if token.project_scope_mode == "selected":
            allowed_ids = frozenset(sp.project_id for sp in token.scoped_projects)

        return ActorContext(
            actor_type=actor_type,
            user_id=token.acting_user_id,
            bot_id=token.acting_bot_id,
            display_name=display_name,
            handle=handle,
            scopes=tuple(token.scopes),
            project_scope_mode=token.project_scope_mode,
            allowed_project_ids=allowed_ids,
        )
