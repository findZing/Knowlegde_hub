"""Healthcheck router reporting API, PostgreSQL, MCP, feature flags, and public `.env` limits."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
async def healthcheck(db: AsyncSession = Depends(get_db)) -> dict[str, object]:
    """Return service health, feature capabilities, and public runtime limits from `.env`.

    Args:
        db: Async database session used to verify PostgreSQL connectivity.

    Returns:
        dict[str, object]: Service health status, feature flags, and public UI limits.
    """
    settings = get_settings()
    db_ok = True
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "database": "ok" if db_ok else "error",
        "mcp_endpoint": "/mcp",
        "features": {
            "google_oauth_enabled": settings.GOOGLE_OAUTH_ENABLED,
            "semantic_search_enabled": settings.EMBEDDING_ENABLED,
            "crawler_fallback_provider": settings.CRAWLER_FALLBACK_PROVIDER,
        },
        "limits": {
            "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
            "allowed_upload_extensions": sorted(settings.allowed_upload_extensions_set),
            "allowed_media_extensions": sorted(settings.allowed_media_extensions_set),
            "crawler_max_depth": settings.CRAWLER_MAX_DEPTH,
            "crawler_max_pages": settings.CRAWLER_MAX_PAGES,
            "mcp_default_token_expire_days": settings.MCP_DEFAULT_TOKEN_EXPIRE_DAYS,
        },
    }
