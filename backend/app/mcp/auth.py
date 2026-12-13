"""ASGI Bearer token authentication middleware for `/mcp` requests."""

import json
from contextvars import ContextVar

from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.database import get_session_factory
from app.core.exceptions import UnauthorizedError
from app.schemas.common import ActorContext
from app.services.auth_service import AuthService

mcp_actor_ctx: ContextVar[ActorContext | None] = ContextVar("mcp_actor_ctx", default=None)


def get_mcp_actor() -> ActorContext:
    """Return the authenticated MCP ActorContext for the current tool invocation.

    Raises:
        UnauthorizedError: If called without a verified MCP Bearer token context.
    """
    actor = mcp_actor_ctx.get()
    if actor is None:
        raise UnauthorizedError("Missing authenticated MCP actor context.")
    return actor


class MCPBearerAuthMiddleware:
    """ASGI middleware authenticating `Authorization: Bearer kh_live_...` on `/mcp`."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Validate Bearer token on HTTP scopes before forwarding to MCPServer."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {k.lower(): v for k, v in scope.get("headers", [])}
        auth_raw = headers.get(b"authorization", b"").decode("utf-8", errors="ignore")
        if not auth_raw.lower().startswith("bearer "):
            await self._send_unauthorized(send, "Missing Authorization: Bearer token.")
            return

        raw_token = auth_raw[7:].strip()
        if not raw_token:
            await self._send_unauthorized(send, "Empty Bearer token.")
            return

        try:
            session_factory = get_session_factory()
            async with session_factory() as session:
                actor = await AuthService(session).authenticate_mcp_token(raw_token)
        except UnauthorizedError as exc:
            await self._send_unauthorized(send, exc.message)
            return

        # Normalize mounted `/mcp` path to "/" so StreamableHTTPASGIApp handles it directly.
        if scope.get("path", "") in ("", "/mcp", "/mcp/"):
            scope = {**scope, "path": "/", "raw_path": b"/"}

        ctx_token = mcp_actor_ctx.set(actor)
        try:
            await self.app(scope, receive, send)
        finally:
            mcp_actor_ctx.reset(ctx_token)

    async def _send_unauthorized(self, send: Send, message: str) -> None:
        """Emit a standardized 401 JSON error response."""
        body = json.dumps(
            {
                "error": {
                    "code": "UNAUTHORIZED",
                    "message": message,
                    "details": {},
                }
            }
        ).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
