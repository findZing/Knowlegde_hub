"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration settings loaded from `.env` and environment variables.

    Attributes:
        DATABASE_URL: Async SQLAlchemy connection string.
        JWT_SECRET_KEY: Secret key for signing JWT access tokens.
        JWT_ALGORITHM: JWT signing algorithm.
        JWT_ACCESS_TOKEN_EXPIRE_MINUTES: Access token lifetime in minutes.
        JWT_REFRESH_TOKEN_EXPIRE_DAYS: Refresh token lifetime in days.
        CORS_ORIGINS: Comma-separated allowed CORS origins.
        GOOGLE_OAUTH_ENABLED: Whether Google OAuth login is enabled.
        GOOGLE_CLIENT_ID: Google OAuth client ID.
        GOOGLE_CLIENT_SECRET: Google OAuth client secret.
        GOOGLE_REDIRECT_URI: Google OAuth callback redirect URI.
        STORAGE_BACKEND: Storage backend identifier (`local`).
        STORAGE_LOCAL_ROOT: Root directory path for uploaded files and media.
        MAX_UPLOAD_SIZE_MB: Maximum allowed upload size per file in megabytes.
        ALLOWED_UPLOAD_EXTENSIONS: Comma-separated allowed upload file extensions.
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
        CRAWLER_FALLBACK_BASE_URL: Custom base URL for fallback crawler provider.
        EMBEDDING_ENABLED: Whether pgvector semantic embeddings are enabled.
        EMBEDDING_PROVIDER: Embedding provider (`openai`, `gemini`, `openai_compatible`).
        EMBEDDING_API_KEY: API key for embedding provider.
        EMBEDDING_BASE_URL: Base URL for OpenAI-compatible embedding endpoint.
        EMBEDDING_MODEL: Embedding model identifier.
        EMBEDDING_DIMENSIONS: Embedding vector dimensionality.
        MCP_SERVER_NAME: Display name of the MCP server.
        MCP_DEFAULT_TOKEN_EXPIRE_DAYS: Default expiration days for new MCP tokens.
        SSE_HEARTBEAT_SECONDS: Interval in seconds between SSE keep-alive comments.
        PUBLIC_APP_URL: Public base URL of the frontend application.
    """

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    DATABASE_URL: str = (
        "postgresql+asyncpg://knowledge_hub:knowledge_hub@localhost:5432/knowledge_hub"
    )

    # Auth & JWT
    JWT_SECRET_KEY: str = "dev-only-change-in-production-via-env"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    CORS_ORIGINS: str = "http://localhost:3000"

    # Google OAuth (Optional)
    GOOGLE_OAUTH_ENABLED: bool = False
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/auth/google/callback"

    # Storage
    STORAGE_BACKEND: str = "local"
    STORAGE_LOCAL_ROOT: str = "/data/uploads"
    MAX_UPLOAD_SIZE_MB: int = 50
    ALLOWED_UPLOAD_EXTENSIONS: str = "pdf,docx,md,txt,png,jpg,jpeg,webp,gif"

    # Crawler
    CRAWLER_TIMEOUT_SECONDS: int = 20
    CRAWLER_MAX_BYTES: int = 5242880
    CRAWLER_MAX_REDIRECTS: int = 5
    CRAWLER_MAX_DEPTH: int = 3
    CRAWLER_MAX_PAGES: int = 20
    CRAWLER_MAX_FILES_PER_SOURCE: int = 20
    CRAWLER_MAX_FILE_BYTES: int = 10485760
    CRAWLER_ALLOWED_ASSET_EXTENSIONS: str = "pdf,docx,md,txt,png,jpg,jpeg,webp,gif,svg"
    CRAWLER_USER_AGENT: str = "KnowledgeHubCrawler/1.0"
    CRAWLER_ALLOW_PRIVATE_NETWORKS: bool = False
    CRAWLER_FALLBACK_PROVIDER: str = "none"
    CRAWLER_FALLBACK_API_KEY: str = ""
    CRAWLER_FALLBACK_BASE_URL: str = ""

    # Semantic Search (Optional)
    EMBEDDING_ENABLED: bool = False
    EMBEDDING_PROVIDER: str = "openai"
    EMBEDDING_API_KEY: str = ""
    EMBEDDING_BASE_URL: str = ""
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIMENSIONS: int = 1536

    # MCP & App
    MCP_SERVER_NAME: str = "knowledge-hub"
    MCP_DEFAULT_TOKEN_EXPIRE_DAYS: int = 90
    SSE_HEARTBEAT_SECONDS: int = 25
    PUBLIC_APP_URL: str = "http://localhost:3000"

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
        Settings: Loaded application settings.
    """
    return Settings()
