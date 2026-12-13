"""Authentication, User profile, AI Agent Bot, and MCP Token schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class UserRegisterRequest(BaseModel):
    """Payload to register a new user account."""

    email: EmailStr
    username: str = Field(min_length=2, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    display_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    locale: Literal["vi", "en"] = "vi"
    theme: Literal["light", "dark"] = "light"


class UserLoginRequest(BaseModel):
    """Payload to authenticate with username or email + password."""

    username_or_email: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class RefreshTokenRequest(BaseModel):
    """Payload to exchange a refresh token for a new token pair."""

    refresh_token: str = Field(min_length=10)


class UserProfileResponse(BaseModel):
    """Public user profile returned by `/auth/*` and `/users/me`."""

    id: UUID
    email: EmailStr
    username: str
    display_name: str
    avatar_url: str | None = None
    locale: str
    theme: str
    is_active: bool
    created_at: datetime


class UserProfileUpdateRequest(BaseModel):
    """Payload to update current user's profile or preferences."""

    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    avatar_url: str | None = None
    locale: Literal["vi", "en"] | None = None
    theme: Literal["light", "dark"] | None = None
    current_password: str | None = None
    new_password: str | None = Field(default=None, min_length=8, max_length=128)


class AuthSessionResponse(BaseModel):
    """Access + refresh token bundle paired with user profile."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: UserProfileResponse


class AgentBotCreateRequest(BaseModel):
    """Payload to create an AI Agent Bot."""

    handle: str = Field(min_length=2, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    display_name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    color: str = "neutral"


class AgentBotUpdateRequest(BaseModel):
    """Payload to update an existing AI Agent Bot."""

    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    color: str | None = None
    is_active: bool | None = None


class AgentBotResponse(BaseModel):
    """AI Agent Bot representation."""

    id: UUID
    owner_user_id: UUID
    handle: str
    display_name: str
    description: str | None = None
    color: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


def _default_mcp_scopes() -> list[Literal["mcp:read", "mcp:write"]]:
    """Return default read+write MCP token scopes."""
    return ["mcp:read", "mcp:write"]


class MCPTokenCreateRequest(BaseModel):
    """Payload to generate a scoped MCP Bearer token."""

    name: str = Field(min_length=1, max_length=120)
    acting_bot_id: UUID | None = None
    acting_self: bool = False
    scopes: list[Literal["mcp:read", "mcp:write"]] = Field(default_factory=_default_mcp_scopes)
    project_scope_mode: Literal["all", "selected"] = "all"
    project_ids: list[UUID] = Field(default_factory=list)
    expires_in_days: int | None = Field(default=None, ge=1, le=3650)


class MCPTokenResponse(BaseModel):
    """MCP Bearer token metadata (never exposes the token hash or raw token)."""

    id: UUID
    name: str
    token_prefix: str
    acting_type: Literal["user", "agent"]
    acting_user_id: UUID | None = None
    acting_bot_id: UUID | None = None
    acting_name: str
    scopes: list[str]
    project_scope_mode: str
    project_ids: list[UUID] = Field(default_factory=list)
    expires_at: datetime | None = None
    last_used_at: datetime | None = None
    revoked_at: datetime | None = None
    created_at: datetime


class MCPTokenCreatedResponse(MCPTokenResponse):
    """One-time response including the plaintext `raw_token` upon creation."""

    raw_token: str
    mcp_config_snippet: dict[str, object]
