"""Authentication, User profile, AI Agent Bot, and MCP Token routers."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.models.auth import User
from app.routers.deps import get_current_user
from app.schemas.auth import (
    AgentBotCreateRequest,
    AgentBotResponse,
    AgentBotUpdateRequest,
    AuthSessionResponse,
    MCPTokenCreatedResponse,
    MCPTokenCreateRequest,
    MCPTokenResponse,
    RefreshTokenRequest,
    UserLoginRequest,
    UserProfileResponse,
    UserProfileUpdateRequest,
    UserRegisterRequest,
)
from app.services.auth_service import AuthService, to_user_profile

router = APIRouter(tags=["auth"])


@router.post(
    "/auth/register", response_model=AuthSessionResponse, status_code=status.HTTP_201_CREATED
)
async def register(
    payload: UserRegisterRequest, db: AsyncSession = Depends(get_db)
) -> AuthSessionResponse:
    """Register a new user account and issue initial tokens."""
    return await AuthService(db).register(payload)


@router.post("/auth/login", response_model=AuthSessionResponse)
async def login(
    payload: UserLoginRequest, db: AsyncSession = Depends(get_db)
) -> AuthSessionResponse:
    """Authenticate a user with username or email + password."""
    return await AuthService(db).login(payload)


@router.post("/auth/refresh", response_model=AuthSessionResponse)
async def refresh(
    payload: RefreshTokenRequest, db: AsyncSession = Depends(get_db)
) -> AuthSessionResponse:
    """Rotate refresh token and issue a fresh token pair."""
    return await AuthService(db).refresh(payload.refresh_token)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(payload: RefreshTokenRequest, db: AsyncSession = Depends(get_db)) -> None:
    """Revoke refresh token."""
    await AuthService(db).logout(payload.refresh_token)


@router.get("/auth/google/start")
async def google_oauth_start(
    state: str | None = Query(default=None), db: AsyncSession = Depends(get_db)
) -> RedirectResponse:
    """Redirect browser to Google OAuth consent screen."""
    url = AuthService(db).build_google_authorize_url(state=state)
    return RedirectResponse(url=url)


@router.get("/auth/google/callback", response_model=AuthSessionResponse)
async def google_oauth_callback(
    code: str = Query(...), db: AsyncSession = Depends(get_db)
) -> AuthSessionResponse | RedirectResponse:
    """Handle Google OAuth callback and issue Knowledge Hub session."""
    session_resp = await AuthService(db).handle_google_callback(code)
    settings = get_settings()
    if settings.PUBLIC_APP_URL:
        return RedirectResponse(
            url=f"{settings.PUBLIC_APP_URL.rstrip('/')}/auth/callback"
            f"#access_token={session_resp.access_token}&refresh_token={session_resp.refresh_token}"
        )
    return session_resp


@router.get("/users/me", response_model=UserProfileResponse)
async def get_me(user: User = Depends(get_current_user)) -> UserProfileResponse:
    """Return authenticated user profile."""
    return to_user_profile(user)


@router.patch("/users/me", response_model=UserProfileResponse)
async def update_me(
    payload: UserProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserProfileResponse:
    """Update authenticated user profile, theme, locale, or password."""
    return await AuthService(db).update_profile(user, payload)


@router.get("/agent-bots", response_model=list[AgentBotResponse])
async def list_agent_bots(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> list[AgentBotResponse]:
    """List AI Agent Bots owned by the current user."""
    return await AuthService(db).list_bots(user)


@router.post("/agent-bots", response_model=AgentBotResponse, status_code=status.HTTP_201_CREATED)
async def create_agent_bot(
    payload: AgentBotCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AgentBotResponse:
    """Create a dedicated AI Agent Bot."""
    return await AuthService(db).create_bot(user, payload)


@router.patch("/agent-bots/{bot_id}", response_model=AgentBotResponse)
async def update_agent_bot(
    bot_id: UUID,
    payload: AgentBotUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AgentBotResponse:
    """Update an owned AI Agent Bot."""
    return await AuthService(db).update_bot(user, bot_id, payload)


@router.delete("/agent-bots/{bot_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agent_bot(
    bot_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete an owned AI Agent Bot."""
    await AuthService(db).delete_bot(user, bot_id)


@router.get("/mcp-tokens", response_model=list[MCPTokenResponse])
async def list_mcp_tokens(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> list[MCPTokenResponse]:
    """List scoped MCP Bearer tokens created by the current user."""
    return await AuthService(db).list_mcp_tokens(user)


@router.post(
    "/mcp-tokens", response_model=MCPTokenCreatedResponse, status_code=status.HTTP_201_CREATED
)
async def create_mcp_token(
    payload: MCPTokenCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MCPTokenCreatedResponse:
    """Generate a new MCP Bearer token (plaintext token shown once)."""
    return await AuthService(db).create_mcp_token(user, payload)


@router.delete("/mcp-tokens/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_mcp_token(
    token_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Revoke an active MCP Bearer token."""
    await AuthService(db).revoke_mcp_token(user, token_id)
