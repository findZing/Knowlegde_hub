"""Pytest fixtures providing an isolated async SQLite database and ASGI test client."""

import asyncio
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

import app.core.database as db_mod
import app.models  # noqa: F401
from app.core.config import get_settings
from app.core.database import Base
from app.main import create_app


@pytest.fixture(autouse=True)
def _configure_test_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point local file storage and secrets to isolated temp directories per test."""
    storage_dir = tmp_path / "uploads"
    storage_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STORAGE_LOCAL_ROOT", str(storage_dir))
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-for-pytest-only-32bytes")
    monkeypatch.setenv("CRAWLER_ALLOW_PRIVATE_NETWORKS", "false")
    monkeypatch.setenv("EMBEDDING_ENABLED", "false")
    get_settings.cache_clear()


@pytest_asyncio.fixture
async def db_engine() -> AsyncGenerator[AsyncEngine, None]:
    """Create a fresh in-memory SQLite engine with foreign keys enabled per test."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_sqlite_fk(dbapi_conn: object, _record: object) -> None:
        cursor = dbapi_conn.cursor()  # type: ignore[attr-defined]
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    db_mod._engine = engine
    db_mod._session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    try:
        yield engine
    finally:
        db_mod._engine = None
        db_mod._session_factory = None
        await engine.dispose()


@pytest_asyncio.fixture
async def client(db_engine: AsyncEngine) -> AsyncGenerator[AsyncClient, None]:
    """Yield an AsyncClient wired directly into FastAPI lifespan + `/mcp`."""
    test_app = create_app()
    started = asyncio.Event()
    stop = asyncio.Event()
    startup_error: list[BaseException] = []

    async def _run_lifespan() -> None:
        try:
            async with test_app.router.lifespan_context(test_app):
                started.set()
                await stop.wait()
        except BaseException as exc:
            startup_error.append(exc)
            started.set()
            raise

    lifespan_task = asyncio.create_task(_run_lifespan())
    await started.wait()
    if startup_error:
        await lifespan_task
    try:
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            yield ac
    finally:
        stop.set()
        await lifespan_task


async def register_and_login(
    client: AsyncClient,
    *,
    email: str,
    username: str,
    display_name: str,
    password: str = "StrongPass123!",
) -> dict[str, str | dict[str, object]]:
    """Register a user and return `{'headers': ..., 'user': ..., 'refresh_token': ...}`."""
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "username": username,
            "display_name": display_name,
            "password": password,
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    return {
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
        "user": body["user"],
        "refresh_token": body["refresh_token"],
    }
