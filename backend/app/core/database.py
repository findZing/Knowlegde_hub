"""Async SQLAlchemy engine, session factory, and cross-dialect column types."""

from collections.abc import AsyncGenerator
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, Text, TypeDecorator
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.engine import Dialect
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.types import TypeEngine

from app.core.config import get_settings


class _EmbeddingVectorType(TypeDecorator[Any]):
    """Dialect-adaptive embedding column reading `EMBEDDING_DIMENSIONS` from `.env`."""

    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        """Resolve `pgvector.Vector(EMBEDDING_DIMENSIONS)` on PostgreSQL or `Text` elsewhere.

        Args:
            dialect: Active SQLAlchemy dialect.

        Returns:
            TypeEngine[Any]: Dialect-specific column descriptor.
        """
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Vector(get_settings().EMBEDDING_DIMENSIONS))
        return dialect.type_descriptor(Text())


# Dialect-adaptive column types: native PostgreSQL types in production,
# portable equivalents on SQLite during fast isolated unit tests.
JSONBType = JSON().with_variant(JSONB(), "postgresql")
TSVectorType = Text().with_variant(TSVECTOR(), "postgresql")
EmbeddingVectorType = _EmbeddingVectorType()


class Base(DeclarativeBase):
    """Declarative base class for all ORM models."""

    type_annotation_map: dict[type[Any], Any] = {
        dict[str, Any]: JSONBType,
        list[str]: JSONBType,
    }


_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Return lazily initialized singleton AsyncEngine configured via `.env`."""
    global _engine
    if _engine is None:
        settings = get_settings()
        engine_kwargs: dict[str, Any] = {
            "pool_pre_ping": True,
            "echo": settings.DB_ECHO,
        }
        if not settings.DATABASE_URL.startswith("sqlite"):
            engine_kwargs["pool_size"] = settings.DB_POOL_SIZE
            engine_kwargs["max_overflow"] = settings.DB_MAX_OVERFLOW
        _engine = create_async_engine(settings.DATABASE_URL, **engine_kwargs)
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
