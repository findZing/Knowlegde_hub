"""Application configuration loaded strictly from `.env` and environment variables."""

import logging
from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration settings loaded strictly from `.env` and environment variables.

    All required runtime parameters must be supplied via environment variables or `.env`
    so no operational defaults, ports, URLs, or secrets are hardcoded in application code.

    Attributes:
        BACKEND_HOST: Bind host for Uvicorn / FastAPI server.
        BACKEND_PORT: Bind port for Uvicorn / FastAPI server.
        LOG_LEVEL: Root logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`).
        DATABASE_URL: Async SQLAlchemy connection string.
        DB_ECHO: Whether SQLAlchemy logs generated SQL statements.
        DB_POOL_SIZE: SQLAlchemy connection pool size (for pooled dialects).
        DB_MAX_OVERFLOW: SQLAlchemy max overflow connections beyond pool size.
        JWT_SECRET_KEY: Secret key for signing JWT access tokens.
        JWT_ALGORITHM: JWT signing algorithm.
        JWT_ACCESS_TOKEN_EXPIRE_MINUTES: Access token lifetime in minutes.
        JWT_REFRESH_TOKEN_EXPIRE_DAYS: Refresh token lifetime in days.
        CORS_ORIGINS: Comma-separated allowed CORS origins.
        OAUTH_HTTP_TIMEOUT_SECONDS: HTTP timeout in seconds for external OAuth token/profile calls.
        GOOGLE_OAUTH_ENABLED: Whether Google OAuth login is enabled.
        GOOGLE_CLIENT_ID: Google OAuth client ID (required when enabled).
        GOOGLE_CLIENT_SECRET: Google OAuth client secret (required when enabled).
        GOOGLE_REDIRECT_URI: Google OAuth callback redirect URI (required when enabled).
        GOOGLE_OAUTH_AUTH_URL: Google OAuth consent endpoint URL (required when enabled).
        GOOGLE_OAUTH_TOKEN_URL: Google OAuth token exchange URL (required when enabled).
        GOOGLE_OAUTH_USERINFO_URL: Google OpenID userinfo URL (required when enabled).
        STORAGE_BACKEND: Storage backend identifier (`local`).
        STORAGE_LOCAL_ROOT: Root directory path for uploaded files and media.
        MAX_UPLOAD_SIZE_MB: Maximum allowed upload size per file in megabytes.
        ALLOWED_UPLOAD_EXTENSIONS: Comma-separated allowed upload file extensions.
        ALLOWED_MEDIA_EXTENSIONS: Comma-separated allowed image extensions for editor/board media.
        CRAWLER_TIMEOUT_SECONDS: HTTP request timeout per crawl request.
        CRAWLER_MAX_BYTES: Maximum response body size in bytes when crawling HTML.
        CRAWLER_MAX_REDIRECTS: Maximum HTTP redirects allowed during crawl.
        CRAWLER_MAX_DEPTH: Hard upper bound for subpage crawl depth.
        CRAWLER_MAX_PAGES: Hard upper bound for pages crawled per source.
        CRAWLER_MAX_FILES_PER_SOURCE: Maximum attached files downloaded per crawled source.
        CRAWLER_MAX_FILE_BYTES: Maximum size in bytes for each downloaded crawl asset.
        CRAWLER_ALLOWED_ASSET_EXTENSIONS: Comma-separated allowed extensions for crawled assets.
        CRAWLER_USER_AGENT: User-Agent header sent by the crawler.
        CRAWLER_ALLOW_PRIVATE_NETWORKS: Whether private/loopback IPs are allowed (dev only).
        CRAWLER_FALLBACK_PROVIDER: Optional fallback provider (`none`, `jina`, `firecrawl`).
        CRAWLER_FALLBACK_API_KEY: API key for fallback crawler provider.
        CRAWLER_FALLBACK_BASE_URL: Base URL for fallback crawler provider (required when active).
        EMBEDDING_ENABLED: Whether pgvector semantic embeddings are enabled.
        EMBEDDING_PROVIDER: Embedding provider (`openai`, `gemini`, `openai_compatible`).
        EMBEDDING_API_KEY: API key for embedding provider.
        EMBEDDING_BASE_URL: Base URL for OpenAI-compatible embedding endpoint.
        EMBEDDING_MODEL: Embedding model identifier.
        EMBEDDING_DIMENSIONS: Embedding vector dimensionality.
        MCP_SERVER_NAME: Display name of the MCP server.
        MCP_DEFAULT_TOKEN_EXPIRE_DAYS: Default expiration days for new MCP tokens.
        MCP_PUBLIC_URL: Public Streamable HTTP `/mcp` URL embedded in token snippets.
        SSE_HEARTBEAT_SECONDS: Interval in seconds between SSE keep-alive comments.
        SSE_QUEUE_MAXSIZE: Maximum buffered SSE events per subscribed client queue.
        PUBLIC_APP_URL: Public base URL of the frontend application.
    """

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Server Host, Port & Logging
    BACKEND_HOST: str = Field(min_length=1)
    BACKEND_PORT: int = Field(ge=1, le=65535)
    LOG_LEVEL: str = Field(min_length=1)

    # Database
    DATABASE_URL: str = Field(min_length=1)
    DB_ECHO: bool
    DB_POOL_SIZE: int = Field(ge=1)
    DB_MAX_OVERFLOW: int = Field(ge=0)

    # Auth & JWT
    JWT_SECRET_KEY: str = Field(min_length=1)
    JWT_ALGORITHM: str = Field(min_length=1)
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(ge=1)
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = Field(ge=1)
    CORS_ORIGINS: str = Field(min_length=1)
    OAUTH_HTTP_TIMEOUT_SECONDS: float = Field(gt=0)

    # Google OAuth (Optional)
    GOOGLE_OAUTH_ENABLED: bool
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = ""
    GOOGLE_OAUTH_AUTH_URL: str = ""
    GOOGLE_OAUTH_TOKEN_URL: str = ""
    GOOGLE_OAUTH_USERINFO_URL: str = ""

    # Storage
    STORAGE_BACKEND: str = Field(min_length=1)
    STORAGE_LOCAL_ROOT: str = Field(min_length=1)
    MAX_UPLOAD_SIZE_MB: int = Field(ge=1)
    ALLOWED_UPLOAD_EXTENSIONS: str = Field(min_length=1)
    ALLOWED_MEDIA_EXTENSIONS: str = Field(min_length=1)

    # Crawler
    CRAWLER_TIMEOUT_SECONDS: int = Field(ge=1)
    CRAWLER_MAX_BYTES: int = Field(ge=1)
    CRAWLER_MAX_REDIRECTS: int = Field(ge=0)
    CRAWLER_MAX_DEPTH: int = Field(ge=1)
    CRAWLER_MAX_PAGES: int = Field(ge=1)
    CRAWLER_MAX_FILES_PER_SOURCE: int = Field(ge=0)
    CRAWLER_MAX_FILE_BYTES: int = Field(ge=1)
    CRAWLER_ALLOWED_ASSET_EXTENSIONS: str = Field(min_length=1)
    CRAWLER_USER_AGENT: str = Field(min_length=1)
    CRAWLER_ALLOW_PRIVATE_NETWORKS: bool
    CRAWLER_FALLBACK_PROVIDER: str = Field(min_length=1)
    CRAWLER_FALLBACK_API_KEY: str = ""
    CRAWLER_FALLBACK_BASE_URL: str = ""

    # Semantic Search (Optional)
    EMBEDDING_ENABLED: bool
    EMBEDDING_PROVIDER: str = Field(min_length=1)
    EMBEDDING_API_KEY: str = ""
    EMBEDDING_BASE_URL: str = ""
    EMBEDDING_MODEL: str = Field(min_length=1)
    EMBEDDING_DIMENSIONS: int = Field(ge=1)

    # MCP, SSE & App URLs
    MCP_SERVER_NAME: str = Field(min_length=1)
    MCP_DEFAULT_TOKEN_EXPIRE_DAYS: int = Field(ge=1)
    MCP_PUBLIC_URL: str = Field(min_length=1)
    SSE_HEARTBEAT_SECONDS: int = Field(ge=1)
    SSE_QUEUE_MAXSIZE: int = Field(ge=1)
    PUBLIC_APP_URL: str = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_cross_field_rules(self) -> "Settings":
        """Validate conditional requirements and log level values across settings."""
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if self.LOG_LEVEL.strip().upper() not in valid_levels:
            raise ValueError(
                f"Invalid LOG_LEVEL '{self.LOG_LEVEL}'. Must be one of {sorted(valid_levels)}."
            )

        if self.GOOGLE_OAUTH_ENABLED:
            missing_oauth = [
                key
                for key, val in (
                    ("GOOGLE_CLIENT_ID", self.GOOGLE_CLIENT_ID),
                    ("GOOGLE_CLIENT_SECRET", self.GOOGLE_CLIENT_SECRET),
                    ("GOOGLE_REDIRECT_URI", self.GOOGLE_REDIRECT_URI),
                    ("GOOGLE_OAUTH_AUTH_URL", self.GOOGLE_OAUTH_AUTH_URL),
                    ("GOOGLE_OAUTH_TOKEN_URL", self.GOOGLE_OAUTH_TOKEN_URL),
                    ("GOOGLE_OAUTH_USERINFO_URL", self.GOOGLE_OAUTH_USERINFO_URL),
                )
                if not val.strip()
            ]
            if missing_oauth:
                raise ValueError(
                    "GOOGLE_OAUTH_ENABLED=true requires non-empty: " + ", ".join(missing_oauth)
                )

        fallback_provider = self.CRAWLER_FALLBACK_PROVIDER.strip().lower()
        if fallback_provider != "none" and not self.CRAWLER_FALLBACK_BASE_URL.strip():
            raise ValueError(
                "CRAWLER_FALLBACK_BASE_URL is required when "
                f"CRAWLER_FALLBACK_PROVIDER='{fallback_provider}'."
            )

        return self

    @property
    def log_level_int(self) -> int:
        """Resolve configured `LOG_LEVEL` string to a standard `logging` integer level."""
        return int(getattr(logging, self.LOG_LEVEL.strip().upper()))

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a cleaned list."""
        return [item.strip() for item in self.CORS_ORIGINS.split(",") if item.strip()]

    @property
    def allowed_upload_extensions_set(self) -> set[str]:
        """Parse allowed upload file extensions in lowercase without leading dots."""
        return {
            item.strip().lower().lstrip(".")
            for item in self.ALLOWED_UPLOAD_EXTENSIONS.split(",")
            if item.strip()
        }

    @property
    def allowed_media_extensions_set(self) -> set[str]:
        """Parse allowed image media extensions in lowercase without leading dots."""
        return {
            item.strip().lower().lstrip(".")
            for item in self.ALLOWED_MEDIA_EXTENSIONS.split(",")
            if item.strip()
        }

    @property
    def crawler_allowed_asset_extensions_set(self) -> set[str]:
        """Parse allowed crawled asset file extensions in lowercase without leading dots."""
        return {
            item.strip().lower().lstrip(".")
            for item in self.CRAWLER_ALLOWED_ASSET_EXTENSIONS.split(",")
            if item.strip()
        }

    @property
    def max_upload_size_bytes(self) -> int:
        """Compute maximum upload size in bytes."""
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def storage_root_path(self) -> Path:
        """Return resolved Path object for local file storage."""
        return Path(self.STORAGE_LOCAL_ROOT)


@lru_cache
def get_settings() -> Settings:
    """Return cached singleton Settings instance.

    Returns:
        Settings: Loaded and validated application settings.
    """
    return Settings()  # type: ignore[call-arg]
