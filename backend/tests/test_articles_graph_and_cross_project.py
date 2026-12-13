"""Tests for Articles, [[links]], footnotes, Obsidian Graph, Cross-Project access & Revisions."""

from httpx import AsyncClient

from tests.conftest import register_and_login


async def test_articles_graph_footnotes_revisions_and_cross_project_isolation(
    client: AsyncClient,
) -> None:
    """Verify wiki-links, footnotes, Obsidian Graph, revisions, and restricted links."""
    alice = await register_and_login(
        client, email="alice_g@example.com", username="alice_g", display_name="Alice G"
    )
    bob = await register_and_login(
        client, email="bob_g@example.com", username="bob_g", display_name="Bob G"
    )
    alice_h = alice["headers"]
    bob_h = bob["headers"]
    assert isinstance(alice_h, dict) and isinstance(bob_h, dict)

    proj_a = (
        await client.post("/api/v1/projects", headers=alice_h, json={"name": "Project Alpha"})
    ).json()["id"]
    proj_b = (
        await client.post("/api/v1/projects", headers=bob_h, json={"name": "Project Beta"})
    ).json()["id"]

    # Bob shares Project Beta with Alice temporarily
    add_alice = await client.post(
        f"/api/v1/projects/{proj_b}/members",
        headers=bob_h,
        json={"username_or_email": "alice_g", "role": "viewer"},
    )
    assert add_alice.status_code == 201
    alice_membership_id = add_alice.json()["id"]

    # Bob creates an article in Project Beta
    beta_art = (
        await client.post(
            f"/api/v1/projects/{proj_b}/articles",
            headers=bob_h,
            json={"title": "Secret Beta Spec", "content_markdown": "Confidential details."},
        )
    ).json()
    beta_art_id = beta_art["id"]

    # Alice creates a storage source and two articles in Project Alpha (linking cross-project too)
    src = (
        await client.post(
            f"/api/v1/projects/{proj_a}/storage/sources",
            headers=alice_h,
            json={
                "source_type": "snippet",
                "title": "Anthropic Agents Note",
                "content_markdown": "Composable agent patterns.",
            },
        )
    ).json()
    target_art = (
        await client.post(
            f"/api/v1/projects/{proj_a}/articles",
            headers=alice_h,
            json={"title": "Agent Patterns", "content_markdown": "Base patterns."},
        )
    ).json()

    main_md = (
        f"# Hybrid RAG\n\n"
        f"See [[article:{target_art['id']}|Agent Patterns]] and "
        f"cross-project [[article:{beta_art_id}|Secret Beta Spec]].\n\n"
        f"> Composable agent patterns. [^1]\n\n"
        f"[^1]: [[source:{src['id']}|Anthropic Agents Note]] — Nguồn: N/A | Upload: 2026-12-13"
    )
    main_art = (
        await client.post(
            f"/api/v1/projects/{proj_a}/articles",
            headers=alice_h,
            json={"title": "Hybrid RAG", "content_markdown": main_md},
        )
    ).json()
    main_id = main_art["id"]

    # All 3 links should resolve as valid while Alice has access to Project Beta
    statuses = {lnk["raw_target_id"]: lnk["status"] for lnk in main_art["resolved_links"]}
    assert statuses[target_art["id"]] == "valid"
    assert statuses[beta_art_id] == "valid"
    assert statuses[src["id"]] == "valid"

    # Local Graph must include root + Agent Patterns + Secret Beta Spec + Storage Source
    local_graph = (
        await client.get(
            f"/api/v1/projects/{proj_a}/articles/{main_id}/graph?depth=1&include_sources=true",
            headers=alice_h,
        )
    ).json()
    node_ids = {n["id"] for n in local_graph["nodes"]}
    assert {main_id, target_art["id"], beta_art_id, src["id"]}.issubset(node_ids)

    # Backlink on target_art must show Hybrid RAG
    target_detail = (
        await client.get(f"/api/v1/projects/{proj_a}/articles/{target_art['id']}", headers=alice_h)
    ).json()
    assert any(b["source_article_id"] == main_id for b in target_detail["backlinks"])

    # Bob revokes Alice's access to Project Beta -> link becomes `restricted` without leaking title
    del_mem = await client.delete(
        f"/api/v1/projects/{proj_b}/members/{alice_membership_id}", headers=bob_h
    )
    assert del_mem.status_code == 204

    rechecked = (
        await client.get(f"/api/v1/projects/{proj_a}/articles/{main_id}", headers=alice_h)
    ).json()
    beta_ref = next(r for r in rechecked["resolved_links"] if r["raw_target_id"] == beta_art_id)
    assert beta_ref["status"] == "restricted"
    assert beta_ref["resolved_title"] is None

    # Optimistic lock conflict on stale expected_version
    upd_ok = await client.patch(
        f"/api/v1/projects/{proj_a}/articles/{main_id}",
        headers=alice_h,
        json={
            "content_markdown": "# Updated v2",
            "create_revision": True,
            "change_summary": "v2 edit",
            "expected_version": 1,
        },
    )
    assert upd_ok.status_code == 200
    assert upd_ok.json()["version"] == 2

    upd_conflict = await client.patch(
        f"/api/v1/projects/{proj_a}/articles/{main_id}",
        headers=alice_h,
        json={"content_markdown": "# Stale", "expected_version": 1},
    )
    assert upd_conflict.status_code == 409

    # Restore v1
    restore_resp = await client.post(
        f"/api/v1/projects/{proj_a}/articles/{main_id}/revisions/1/restore", headers=alice_h
    )
    assert restore_resp.status_code == 200
    assert restore_resp.json()["version"] == 3
    assert "Hybrid RAG" in restore_resp.json()["content_markdown"]

    # Deleting target_art marks outgoing link as `broken`
    await client.delete(f"/api/v1/projects/{proj_a}/articles/{target_art['id']}", headers=alice_h)
    after_del = (
        await client.get(f"/api/v1/projects/{proj_a}/articles/{main_id}", headers=alice_h)
    ).json()
    broken_ref = next(
        r for r in after_del["resolved_links"] if r["raw_target_id"] == target_art["id"]
    )
    assert broken_ref["status"] == "broken"
