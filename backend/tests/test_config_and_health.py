"""Tests for fail-fast environment configuration, health limits, and MCP_PUBLIC_URL."""

import pytest
from httpx import AsyncClient
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from tests.conftest import register_and_login


def test_settings_fail_fast_when_required_env_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify Settings raises ValidationError if required variables are absent."""
    monkeypatch.delenv("BACKEND_PORT", raising=False)
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_settings_validate_conditional_oauth_and_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify conditional validation when Google OAuth or fallback crawler is enabled."""
    monkeypatch.setenv("GOOGLE_OAUTH_ENABLED", "true")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]

    monkeypatch.setenv("GOOGLE_OAUTH_ENABLED", "false")
    monkeypatch.setenv("CRAWLER_FALLBACK_PROVIDER", "jina")
    monkeypatch.setenv("CRAWLER_FALLBACK_BASE_URL", "")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]


async def test_health_exposes_features_and_env_limits(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify `/api/v1/health` exposes configured `.env` limits for frontend sync."""
    monkeypatch.setenv("CRAWLER_MAX_DEPTH", "4")
    monkeypatch.setenv("CRAWLER_MAX_PAGES", "35")
    monkeypatch.setenv("MCP_DEFAULT_TOKEN_EXPIRE_DAYS", "45")
    get_settings.cache_clear()

    resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["features"]["google_oauth_enabled"] is False
    assert body["limits"]["crawler_max_depth"] == 4
    assert body["limits"]["crawler_max_pages"] == 35
    assert body["limits"]["mcp_default_token_expire_days"] == 45


async def test_mcp_token_snippet_uses_mcp_public_url(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify generated MCP snippet uses `MCP_PUBLIC_URL` rather than frontend `PUBLIC_APP_URL`."""
    monkeypatch.setenv("PUBLIC_APP_URL", "http://localhost:3100")
    monkeypatch.setenv("MCP_PUBLIC_URL", "http://localhost:8100/mcp")
    get_settings.cache_clear()

    owner = await register_and_login(
        client, email="cfg@example.com", username="cfguser", display_name="Config User"
    )
    headers = owner["headers"]
    assert isinstance(headers, dict)

    resp = await client.post(
        "/api/v1/mcp-tokens",
        headers=headers,
        json={
            "name": "Custom Port Token",
            "scopes": ["mcp:read"],
            "project_scope_mode": "all",
        },
    )
    assert resp.status_code == 201, resp.text
    snippet = resp.json()["mcp_config_snippet"]
    assert snippet["mcpServers"]["knowledge-hub"]["url"] == "http://localhost:8100/mcp"
