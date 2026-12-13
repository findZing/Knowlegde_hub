"""FastAPI application factory, lifespan management, CORS, REST routers, and `/mcp` mount."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import Response
from starlette.routing import Route

from app.core.config import get_settings
from app.core.database import dispose_engine
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, request_id_ctx
from app.mcp.auth import MCPBearerAuthMiddleware
from app.mcp.server import build_mcp_asgi_app, mcp_server
from app.routers import articles, auth, boards, events, folders, health, projects, search, storage


def create_app() -> FastAPI:
    """Create and configure the Knowledge Hub FastAPI application.

    Returns:
        FastAPI: Configured ASGI application with `/api/v1/*` and `/mcp`.
    """
    settings = get_settings()
    configure_logging(settings.log_level_int)
    mcp_asgi_app = build_mcp_asgi_app()
    session_manager = mcp_server.session_manager

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        """Manage MCP Streamable HTTP session manager and dispose DB pool on shutdown."""
        async with session_manager.run():
            yield
        await dispose_engine()

    application = FastAPI(
        title="Knowledge Hub API",
        version="0.1.0",
        description=(
            "Knowledge management, interconnected Markdown articles, visual boards, and MCP."
        ),
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def attach_request_id(request: Request, call_next: object) -> Response:
        req_id = request.headers.get("X-Request-ID") or uuid4().hex[:12]
        token = request_id_ctx.set(req_id)
        try:
            response: Response = await call_next(request)  # type: ignore[operator]
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            request_id_ctx.reset(token)

    register_exception_handlers(application)

    api_prefix = "/api/v1"
    application.include_router(health.router, prefix=api_prefix)
    application.include_router(auth.router, prefix=api_prefix)
    application.include_router(projects.router, prefix=api_prefix)
    application.include_router(folders.router, prefix=api_prefix)
    application.include_router(storage.router, prefix=api_prefix)
    application.include_router(articles.router, prefix=api_prefix)
    application.include_router(boards.router, prefix=api_prefix)
    application.include_router(search.router, prefix=api_prefix)
    application.include_router(events.router, prefix=api_prefix)

    mcp_protected_app = MCPBearerAuthMiddleware(mcp_asgi_app)
    application.router.routes.append(
        Route("/mcp", endpoint=mcp_protected_app, include_in_schema=False)
    )
    application.router.routes.append(
        Route("/mcp/", endpoint=mcp_protected_app, include_in_schema=False)
    )
    return application


app = create_app()
