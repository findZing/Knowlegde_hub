"""Pytest fixtures providing an isolated async SQLite database and ASGI test client."""

import asyncio
import os
import tempfile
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

# Deterministic test environment variables loaded before importing `app.*`
# because `Settings` strictly requires all configuration from env (fail-fast).
TEST_ENV_DEFAULTS: dict[str, str] = {
    "BACKEND_HOST": "127.0.0.1",
    "BACKEND_PORT": "8000",
    "LOG_LEVEL": "INFO",
    "DATABASE_URL": "sqlite+aiosqlite:///:memory:",
    "DB_ECHO": "false",
    "DB_POOL_SIZE": "5",
    "DB_MAX_OVERFLOW": "10",
    "JWT_SECRET_KEY": "test-secret-key-for-pytest-only-32bytes",
    "JWT_ALGORITHM": "HS256",
    "JWT_ACCESS_TOKEN_EXPIRE_MINUTES": "30",
    "JWT_REFRESH_TOKEN_EXPIRE_DAYS": "30",
    "CORS_ORIGINS": "http://localhost:3000",
    "OAUTH_HTTP_TIMEOUT_SECONDS": "15",
    "GOOGLE_OAUTH_ENABLED": "false",
    "GOOGLE_CLIENT_ID": "",
    "GOOGLE_CLIENT_SECRET": "",
    "GOOGLE_REDIRECT_URI": "http://localhost:8000/api/v1/auth/google/callback",
    "GOOGLE_OAUTH_AUTH_URL": "https://accounts.google.com/o/oauth2/v2/auth",
    "GOOGLE_OAUTH_TOKEN_URL": "https://oauth2.googleapis.com/token",
    "GOOGLE_OAUTH_USERINFO_URL": "https://openidconnect.googleapis.com/v1/userinfo",
    "STORAGE_BACKEND": "local",
    "STORAGE_LOCAL_ROOT": str(Path(tempfile.gettempdir()) / "kh_pytest_uploads"),
    "MAX_UPLOAD_SIZE_MB": "50",
    "ALLOWED_UPLOAD_EXTENSIONS": "pdf,docx,md,txt,png,jpg,jpeg,webp,gif",
    "ALLOWED_MEDIA_EXTENSIONS": "png,jpg,jpeg,webp,gif",
    "CRAWLER_TIMEOUT_SECONDS": "20",
    "CRAWLER_MAX_BYTES": "5242880",
    "CRAWLER_MAX_REDIRECTS": "5",
    "CRAWLER_MAX_DEPTH": "3",
    "CRAWLER_MAX_PAGES": "20",
    "CRAWLER_MAX_FILES_PER_SOURCE": "20",
    "CRAWLER_MAX_FILE_BYTES": "10485760",
    "CRAWLER_ALLOWED_ASSET_EXTENSIONS": "pdf,docx,md,txt,png,jpg,jpeg,webp,gif,svg",
    "CRAWLER_USER_AGENT": "KnowledgeHubCrawler/1.0",
    "CRAWLER_ALLOW_PRIVATE_NETWORKS": "false",
    "CRAWLER_FALLBACK_PROVIDER": "none",
    "CRAWLER_FALLBACK_API_KEY": "",
    "CRAWLER_FALLBACK_BASE_URL": "",
    "EMBEDDING_ENABLED": "false",
    "EMBEDDING_PROVIDER": "openai",
    "EMBEDDING_API_KEY": "",
    "EMBEDDING_BASE_URL": "",
    "EMBEDDING_MODEL": "text-embedding-3-small",
    "EMBEDDING_DIMENSIONS": "1536",
    "MCP_SERVER_NAME": "knowledge-hub",
    "MCP_DEFAULT_TOKEN_EXPIRE_DAYS": "90",
    "MCP_PUBLIC_URL": "http://localhost:8000/mcp",
    "SSE_HEARTBEAT_SECONDS": "25",
    "SSE_QUEUE_MAXSIZE": "256",
    "PUBLIC_APP_URL": "http://localhost:3000",
}

for _env_key, _env_val in TEST_ENV_DEFAULTS.items():
    os.environ.setdefault(_env_key, _env_val)

import app.core.database as db_mod  # noqa: E402
import app.models  # noqa: E402, F401
from app.core.config import get_settings  # noqa: E402
from app.core.database import Base  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(autouse=True)
def _configure_test_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Populate isolated test environment variables and temp storage directory per test."""
    storage_dir = tmp_path / "uploads"
    storage_dir.mkdir(parents=True, exist_ok=True)
    for key, value in TEST_ENV_DEFAULTS.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("STORAGE_LOCAL_ROOT", str(storage_dir))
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
