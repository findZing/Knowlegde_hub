"""Tests for Auth, Users, AI Agent Bots, MCP Tokens, Projects, and RBAC."""

from httpx import AsyncClient

from tests.conftest import register_and_login


async def test_auth_lifecycle_and_profile(client: AsyncClient) -> None:
    """Verify register, login, refresh token rotation, logout, and profile update."""
    reg = await register_and_login(
        client,
        email="alice@example.com",
        username="alice",
        display_name="Alice Nguyen",
    )
    headers = reg["headers"]
    assert isinstance(headers, dict)

    me_resp = await client.get("/api/v1/users/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["username"] == "alice"

    patch_resp = await client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"locale": "en", "theme": "dark", "display_name": "Alice N."},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["theme"] == "dark"

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"username_or_email": "alice", "password": "StrongPass123!"},
    )
    assert login_resp.status_code == 200
    refresh_tok = login_resp.json()["refresh_token"]

    ref_resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
    assert ref_resp.status_code == 200
    new_refresh = ref_resp.json()["refresh_token"]
    assert new_refresh != refresh_tok

    # Re-using rotated refresh token must fail
    reuse_resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
    assert reuse_resp.status_code == 401

    logout_resp = await client.post("/api/v1/auth/logout", json={"refresh_token": new_refresh})
    assert logout_resp.status_code == 204


async def test_project_rbac_sharing_bots_and_mcp_tokens(client: AsyncClient) -> None:
    """Verify Project creation (default Kanban), RBAC roles, AI Agent Bots, and MCP tokens."""
    owner = await register_and_login(
        client, email="owner@example.com", username="owner1", display_name="Owner One"
    )
    viewer = await register_and_login(
        client, email="viewer@example.com", username="viewer1", display_name="Viewer One"
    )
    owner_h = owner["headers"]
    viewer_h = viewer["headers"]
    assert isinstance(owner_h, dict) and isinstance(viewer_h, dict)

    proj_resp = await client.post(
        "/api/v1/projects",
        headers=owner_h,
        json={"name": "AI Research Vault", "description": "Core KB", "color": "blue"},
    )
    assert proj_resp.status_code == 201
    project_id = proj_resp.json()["id"]

    # Default 4 Storage Kanban columns must exist
    cols_resp = await client.get(f"/api/v1/projects/{project_id}/storage/columns", headers=owner_h)
    assert cols_resp.status_code == 200
    assert [c["name"] for c in cols_resp.json()] == ["Inbox", "Reading", "Processed", "Archived"]

    # Invite viewer as read-only member
    add_mem = await client.post(
        f"/api/v1/projects/{project_id}/members",
        headers=owner_h,
        json={"username_or_email": "viewer1", "role": "viewer"},
    )
    assert add_mem.status_code == 201

    # Viewer can read overview, cannot create folder
    ov_resp = await client.get(f"/api/v1/projects/{project_id}/overview", headers=viewer_h)
    assert ov_resp.status_code == 200
    deny_folder = await client.post(
        f"/api/v1/projects/{project_id}/folders",
        headers=viewer_h,
        json={"module": "storage", "name": "Denied"},
    )
    assert deny_folder.status_code == 403

    # Owner creates an AI Agent Bot, attaches it, and issues an MCP token
    bot_resp = await client.post(
        "/api/v1/agent-bots",
        headers=owner_h,
        json={"handle": "research_bot", "display_name": "Research Agent", "color": "emerald"},
    )
    assert bot_resp.status_code == 201
    bot_id = bot_resp.json()["id"]

    attach_bot = await client.post(
        f"/api/v1/projects/{project_id}/members",
        headers=owner_h,
        json={"bot_id": bot_id, "role": "agent"},
    )
    assert attach_bot.status_code == 201
    assert attach_bot.json()["role"] == "agent"

    tok_resp = await client.post(
        "/api/v1/mcp-tokens",
        headers=owner_h,
        json={
            "name": "Bot Key",
            "acting_bot_id": bot_id,
            "scopes": ["mcp:read", "mcp:write"],
            "project_scope_mode": "selected",
            "project_ids": [project_id],
        },
    )
    assert tok_resp.status_code == 201
    tok_data = tok_resp.json()
    assert tok_data["raw_token"].startswith("kh_live_")
    assert tok_data["acting_type"] == "agent"

    # List tokens must NOT leak raw_token
    list_toks = await client.get("/api/v1/mcp-tokens", headers=owner_h)
    assert list_toks.status_code == 200
    assert "raw_token" not in list_toks.json()[0]

    revoke_resp = await client.delete(f"/api/v1/mcp-tokens/{tok_data['id']}", headers=owner_h)
    assert revoke_resp.status_code == 204
