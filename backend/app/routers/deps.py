"""FastAPI authentication dependencies resolving JWT Bearer tokens into ActorContext."""

from uuid import UUID

from fastapi import Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import UnauthorizedError
from app.core.security import decode_access_token
from app.models.auth import User
from app.repositories.user_repo import UserRepository
from app.schemas.common import ActorContext


def _extract_bearer_token(request: Request, token_query: str | None = None) -> str:
    """Extract Bearer token from Authorization header or optional `?token=` SSE fallback."""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        raw = auth_header[7:].strip()
        if raw:
            return raw
    if token_query and token_query.strip():
        return token_query.strip()
    raise UnauthorizedError("Missing Bearer access token.")


async def get_current_user(
    request: Request,
    token: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Resolve the currently authenticated human User from JWT."""
    raw_token = _extract_bearer_token(request, token)
    payload = decode_access_token(raw_token)
    try:
        user_id = UUID(str(payload["sub"]))
    except ValueError as exc:
        raise UnauthorizedError("Invalid subject UUID in access token.") from exc

    user = await UserRepository(db).get_by_id(user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("User account not found or inactive.")
    return user


async def get_current_actor(user: User = Depends(get_current_user)) -> ActorContext:
    """Build ActorContext representing the authenticated human User."""
    return ActorContext(
        actor_type="user",
        user_id=user.id,
        bot_id=None,
        display_name=user.display_name,
        handle=user.username,
    )
