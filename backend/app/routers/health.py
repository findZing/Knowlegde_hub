"""Healthcheck router reporting API, PostgreSQL, MCP, and optional feature flags."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
async def healthcheck(db: AsyncSession = Depends(get_db)) -> dict[str, object]:
    """Return service health and feature capabilities (`google_oauth`, `semantic_search`, `mcp`)."""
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
    }
