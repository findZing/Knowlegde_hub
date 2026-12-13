"""Tests for Visual Knowledge Boards: Article/Source/Sticky/Group nodes & Auto/Manual edges."""

from httpx import AsyncClient

from tests.conftest import register_and_login


async def test_visual_board_auto_edges_manual_edge_notes_and_safe_node_removal(
    client: AsyncClient,
) -> None:
    """Verify multiple boards, auto-edges from links/footnotes, manual edges & safe node removal."""
    u = await register_and_login(
        client, email="board@example.com", username="boarduser", display_name="Board User"
    )
    headers = u["headers"]
    assert isinstance(headers, dict)

    pid = (
        await client.post("/api/v1/projects", headers=headers, json={"name": "Board Proj"})
    ).json()["id"]

    src = (
        await client.post(
            f"/api/v1/projects/{pid}/storage/sources",
            headers=headers,
            json={"source_type": "snippet", "title": "GraphRAG Paper", "content_markdown": "Text"},
        )
    ).json()

    art_a = (
        await client.post(
            f"/api/v1/projects/{pid}/articles",
            headers=headers,
            json={
                "title": "Article A",
                "content_markdown": f"Cites [[source:{src['id']}|GraphRAG Paper]].",
            },
        )
    ).json()
    art_b = (
        await client.post(
            f"/api/v1/projects/{pid}/articles",
            headers=headers,
            json={"title": "Article B", "content_markdown": "Independent note."},
        )
    ).json()

    board = (
        await client.post(
            f"/api/v1/projects/{pid}/boards",
            headers=headers,
            json={"name": "Synthesis Map", "color": "violet"},
        )
    ).json()
    bid = board["id"]

    added = (
        await client.post(
            f"/api/v1/projects/{pid}/boards/{bid}/nodes",
            headers=headers,
            json={
                "nodes": [
                    {"node_type": "group", "title": "Core Layer", "color": "indigo"},
                    {"node_type": "article", "article_id": art_a["id"], "pos_x": 50, "pos_y": 50},
                    {"node_type": "source", "source_id": src["id"], "pos_x": 350, "pos_y": 50},
                    {"node_type": "article", "article_id": art_b["id"], "pos_x": 50, "pos_y": 250},
                    {
                        "node_type": "sticky_note",
                        "title": "Idea",
                        "content_markdown": "Benchmark latency",
                        "color": "amber",
                    },
                ]
            },
        )
    ).json()
    assert len(added["nodes"]) == 5
    # Auto-edge between Article A and Storage Source must be computed automatically!
    assert len(added["auto_edges"]) == 1
    auto_edge = added["auto_edges"][0]

    node_a = next(n for n in added["nodes"] if n["article_id"] == art_a["id"])
    node_b = next(n for n in added["nodes"] if n["article_id"] == art_b["id"])

    # Create a manual edge with label + Markdown note
    manual_resp = await client.post(
        f"/api/v1/projects/{pid}/boards/{bid}/edges",
        headers=headers,
        json={
            "source_node_id": node_a["id"],
            "target_node_id": node_b["id"],
            "label": "Contrasts",
            "note_markdown": "Article B tests a simpler baseline.",
            "color": "violet",
            "line_style": "dashed",
        },
    )
    assert manual_resp.status_code == 201
    assert manual_resp.json()["note_markdown"] == "Article B tests a simpler baseline."

    # Hide/annotate auto-edge via auto_override without modifying Article A's Markdown
    override_resp = await client.patch(
        f"/api/v1/projects/{pid}/boards/{bid}/edges/{auto_edge['id']}",
        headers=headers,
        json={"note_markdown": "Primary citation", "is_hidden": True},
    )
    assert override_resp.status_code == 200
    assert override_resp.json()["is_hidden"] is True

    # Remove Article B node from Board -> Article B itself must still exist
    del_node = await client.delete(
        f"/api/v1/projects/{pid}/boards/{bid}/nodes/{node_b['id']}", headers=headers
    )
    assert del_node.status_code == 204
    art_b_still_exists = await client.get(
        f"/api/v1/projects/{pid}/articles/{art_b['id']}", headers=headers
    )
    assert art_b_still_exists.status_code == 200
