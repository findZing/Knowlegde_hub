"""Async SQLAlchemy engine, session factory, and cross-dialect column types."""

from collections.abc import AsyncGenerator
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, Text
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

# Dialect-adaptive column types: native PostgreSQL types in production,
# portable equivalents on SQLite during fast isolated unit tests.
JSONBType = JSON().with_variant(JSONB(), "postgresql")
TSVectorType = Text().with_variant(TSVECTOR(), "postgresql")
EmbeddingVectorType = Text().with_variant(Vector(1536), "postgresql")


class Base(DeclarativeBase):
    """Declarative base class for all ORM models."""

    type_annotation_map: dict[type[Any], Any] = {
        dict[str, Any]: JSONBType,
        list[str]: JSONBType,
    }


_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Return lazily initialized singleton AsyncEngine."""
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.DATABASE_URL,
            pool_pre_ping=True,
            echo=False,
        )
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return lazily initialized singleton async_sessionmaker."""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _session_factory


async def dispose_engine() -> None:
    """Dispose the global AsyncEngine during application shutdown."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an AsyncSession per request.

    Yields:
        AsyncSession: Database session.
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        yield session
