"""Tests for Streamable HTTP `/mcp` authentication, 4 tool groups, revisions, and SSE."""

import asyncio

from httpx import AsyncClient

from app.services.sse_bus import get_sse_bus
from tests.conftest import register_and_login


async def _mcp_call(
    client: AsyncClient,
    *,
    token: str | None,
    method: str,
    params: dict | None = None,
    req_id: int = 1,
) -> tuple[int, dict]:
    """Send a JSON-RPC 2.0 request to Streamable HTTP `/mcp`."""
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    resp = await client.post(
        "/mcp",
        headers=headers,
        json={"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}},
    )
    return resp.status_code, resp.json()


async def test_mcp_auth_four_tool_groups_and_sse_events(client: AsyncClient) -> None:
    """Verify `/mcp` Bearer enforcement, all 4 MCP tool groups, Agent revisions, and SSE push."""
    owner = await register_and_login(
        client, email="mcp@example.com", username="mcpuser", display_name="MCP User"
    )
    headers = owner["headers"]
    assert isinstance(headers, dict)

    proj_a = (
        await client.post("/api/v1/projects", headers=headers, json={"name": "MCP Project"})
    ).json()["id"]
    proj_b = (
        await client.post("/api/v1/projects", headers=headers, json={"name": "Other Project"})
    ).json()["id"]

    bot = (
        await client.post(
            "/api/v1/agent-bots",
            headers=headers,
            json={"handle": "synth_bot", "display_name": "Synth Bot"},
        )
    ).json()
    await client.post(
        f"/api/v1/projects/{proj_a}/members",
        headers=headers,
        json={"bot_id": bot["id"], "role": "agent"},
    )

    # Read-only token scoped to proj_a
    ro_tok = (
        await client.post(
            "/api/v1/mcp-tokens",
            headers=headers,
            json={
                "name": "RO Token",
                "acting_bot_id": bot["id"],
                "scopes": ["mcp:read"],
                "project_scope_mode": "selected",
                "project_ids": [proj_a],
            },
        )
    ).json()["raw_token"]

    # Read-write token scoped to proj_a
    rw_tok = (
        await client.post(
            "/api/v1/mcp-tokens",
            headers=headers,
            json={
                "name": "RW Token",
                "acting_bot_id": bot["id"],
                "scopes": ["mcp:read", "mcp:write"],
                "project_scope_mode": "selected",
                "project_ids": [proj_a],
            },
        )
    ).json()

    # 1) Missing or invalid Bearer token -> 401
    status_unauth, _ = await _mcp_call(client, token=None, method="tools/list")
    assert status_unauth == 401
    status_bad, _ = await _mcp_call(client, token="kh_live_invalid", method="tools/list")
    assert status_bad == 401

    # 2) Initialize & tools/list returns all 18 tools
    status_list, body_list = await _mcp_call(client, token=ro_tok, method="tools/list")
    assert status_list == 200
    tool_names = {t["name"] for t in body_list["result"]["tools"]}
    assert len(tool_names) == 18
    assert {"list_projects", "add_storage_source", "create_article", "upsert_board_edge"}.issubset(
        tool_names
    )

    # 3) Read-only token cannot invoke write tool
    _, ro_write = await _mcp_call(
        client,
        token=ro_tok,
        method="tools/call",
        params={
            "name": "create_article",
            "arguments": {
                "project_id": proj_a,
                "title": "Blocked",
                "content_markdown": "Denied",
            },
        },
    )
    assert ro_write["result"]["structuredContent"]["ok"] is False
    assert ro_write["result"]["structuredContent"]["error"]["code"] == "FORBIDDEN"

    # 4) Scoped token cannot access proj_b
    _, cross_read = await _mcp_call(
        client,
        token=ro_tok,
        method="tools/call",
        params={"name": "get_project_structure", "arguments": {"project_id": proj_b}},
    )
    assert cross_read["result"]["structuredContent"]["ok"] is False
    assert cross_read["result"]["structuredContent"]["error"]["code"] == "FORBIDDEN"

    # Subscribe to SSE bus before MCP writes
    from uuid import UUID

    sse_queue = get_sse_bus().subscribe(UUID(proj_a))
    try:
        # 5) RW token adds a link-only Storage source, creates Article, cites source, creates Board
        _, src_res = await _mcp_call(
            client,
            token=rw_tok["raw_token"],
            method="tools/call",
            params={
                "name": "add_storage_source",
                "arguments": {
                    "project_id": proj_a,
                    "source_type": "snippet",
                    "title": "MCP Research Snippet",
                    "content_markdown": "Streamable HTTP replaces legacy SSE transport.",
                    "tag_names": ["MCP"],
                },
            },
        )
        src_payload = src_res["result"]["structuredContent"]
        assert src_payload["ok"] is True
        src_id = src_payload["data"]["id"]

        _, art_res = await _mcp_call(
            client,
            token=rw_tok["raw_token"],
            method="tools/call",
            params={
                "name": "create_article",
                "arguments": {
                    "project_id": proj_a,
                    "title": "MCP Architecture Summary",
                    "content_markdown": "Initial draft.",
                },
            },
        )
        art_id = art_res["result"]["structuredContent"]["data"]["id"]

        _, cite_res = await _mcp_call(
            client,
            token=rw_tok["raw_token"],
            method="tools/call",
            params={
                "name": "append_source_citation",
                "arguments": {
                    "project_id": proj_a,
                    "article_id": art_id,
                    "source_id": src_id,
                    "excerpt": "Streamable HTTP replaces legacy SSE transport.",
                    "section_heading": "Transport",
                },
            },
        )
        cite_payload = cite_res["result"]["structuredContent"]
        assert cite_payload["ok"] is True
        assert cite_payload["data"]["article"]["version"] == 2
        assert cite_payload["data"]["article"]["last_editor"]["type"] == "agent"

        _, board_res = await _mcp_call(
            client,
            token=rw_tok["raw_token"],
            method="tools/call",
            params={
                "name": "create_board",
                "arguments": {"project_id": proj_a, "name": "Agent Curated Board"},
            },
        )
        board_id = board_res["result"]["structuredContent"]["data"]["id"]

        _, nodes_res = await _mcp_call(
            client,
            token=rw_tok["raw_token"],
            method="tools/call",
            params={
                "name": "add_board_nodes",
                "arguments": {
                    "project_id": proj_a,
                    "board_id": board_id,
                    "nodes": [
                        {"node_type": "article", "article_id": art_id, "pos_x": 0, "pos_y": 0},
                        {"node_type": "source", "source_id": src_id, "pos_x": 300, "pos_y": 0},
                    ],
                },
            },
        )
        board_data = nodes_res["result"]["structuredContent"]["data"]
        assert len(board_data["auto_edges"]) == 1

        # Verify SSE events were emitted for the MCP operations
        emitted_events: list[str] = []
        while not sse_queue.empty():
            evt = await asyncio.wait_for(sse_queue.get(), timeout=1.0)
            emitted_events.append(evt.event)
        assert "source.created" in emitted_events
        assert "article.created" in emitted_events
        assert "article.updated" in emitted_events
        assert "board.changed" in emitted_events
    finally:
        get_sse_bus().unsubscribe(UUID(proj_a), sse_queue)

    # Overview activity log must attribute AI Agent actions properly
    ov = (await client.get(f"/api/v1/projects/{proj_a}/overview", headers=headers)).json()
    assert any(a["actor"]["type"] == "agent" for a in ov["recent_activities"])

    # Revoking RW token immediately blocks /mcp
    await client.delete(f"/api/v1/mcp-tokens/{rw_tok['id']}", headers=headers)
    status_revoked, _ = await _mcp_call(client, token=rw_tok["raw_token"], method="tools/list")
    assert status_revoked == 401
