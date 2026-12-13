"""Tests for nested folders, optional URL crawling, crawl levels, SSRF, uploads & citations."""

import respx
from httpx import AsyncClient, Response

from tests.conftest import register_and_login


async def test_nested_folders_cycle_guard_and_safe_delete(client: AsyncClient) -> None:
    """Verify nested folders, cycle rejection, and safe `move_to_parent` deletion."""
    u = await register_and_login(
        client, email="fuser@example.com", username="fuser", display_name="Folder User"
    )
    headers = u["headers"]
    assert isinstance(headers, dict)

    proj = await client.post("/api/v1/projects", headers=headers, json={"name": "Folder Proj"})
    pid = proj.json()["id"]

    parent = await client.post(
        f"/api/v1/projects/{pid}/folders",
        headers=headers,
        json={"module": "storage", "name": "Papers", "color": "blue"},
    )
    assert parent.status_code == 201
    parent_id = parent.json()["id"]

    child = await client.post(
        f"/api/v1/projects/{pid}/folders",
        headers=headers,
        json={"module": "storage", "parent_id": parent_id, "name": "RAG", "color": "emerald"},
    )
    assert child.status_code == 201
    child_id = child.json()["id"]

    # Moving parent inside child must fail
    cycle_resp = await client.patch(
        f"/api/v1/projects/{pid}/folders/{parent_id}",
        headers=headers,
        json={"parent_id": child_id},
    )
    assert cycle_resp.status_code == 422

    # Deleting parent with move_to_parent promotes child to root
    del_resp = await client.delete(
        f"/api/v1/projects/{pid}/folders/{parent_id}?mode=move_to_parent", headers=headers
    )
    assert del_resp.status_code == 204

    tree = await client.get(f"/api/v1/projects/{pid}/folders?module=storage", headers=headers)
    assert len(tree.json()) == 1
    assert tree.json()[0]["id"] == child_id
    assert tree.json()[0]["parent_id"] is None


async def test_optional_crawl_off_saves_link_only_and_on_saves_assets_and_subpages(
    client: AsyncClient, monkeypatch: object
) -> None:
    """Verify `enable_crawl=False` (link-only), `page_with_assets` (files+links), and `subpages`."""
    # Avoid real DNS calls inside sandbox by stubbing socket.getaddrinfo to public IP
    import socket

    def _fake_getaddrinfo(host: str, port: object, *args: object, **kwargs: object) -> list[tuple]:
        if host in ("127.0.0.1", "localhost"):
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 80))]
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]

    monkeypatch.setattr(socket, "getaddrinfo", _fake_getaddrinfo)  # type: ignore[attr-defined]

    u = await register_and_login(
        client, email="suser@example.com", username="suser", display_name="Storage User"
    )
    headers = u["headers"]
    assert isinstance(headers, dict)

    proj = await client.post("/api/v1/projects", headers=headers, json={"name": "Storage Proj"})
    pid = proj.json()["id"]

    # 1) SSRF block on private/loopback IP
    ssrf_resp = await client.post(
        f"/api/v1/projects/{pid}/storage/sources",
        headers=headers,
        json={"source_type": "url", "url": "http://169.254.169.254/latest/meta-data/"},
    )
    assert ssrf_resp.status_code == 400
    assert ssrf_resp.json()["error"]["code"] == "SSRF_BLOCKED"

    # 2) Optional crawl OFF -> saves URL link only, no network calls
    link_only = await client.post(
        f"/api/v1/projects/{pid}/storage/sources",
        headers=headers,
        json={
            "source_type": "url",
            "title": "MCP Spec Link",
            "url": "https://example.com/mcp-spec",
            "enable_crawl": False,
        },
    )
    assert link_only.status_code == 201
    link_data = link_only.json()
    assert link_data["crawl_enabled"] is False
    assert link_data["crawl_status"] == "none"
    assert link_data["content_markdown"] == ""
    assert link_data["crawled_files"] == []
    assert link_data["extracted_links"] == []
    link_source_id = link_data["id"]

    # 3) Trigger crawl later with `subpages` level (saves files, links, and child subpage)
    root_html = """
    <html><head><title>AI Agents Guide</title></head>
    <body>
      <article>
        <h1>Building Effective Agents</h1>
        <p>Use simple composable patterns.</p>
        <a href="/docs/guide.txt">Download Guide TXT</a>
        <a href="/subpage-1">Subpage Architecture</a>
        <a href="https://external.example.org/ref">External Ref</a>
        <img src="/diagram.png" alt="Architecture"/>
      </article>
    </body></html>
    """
    subpage_html = """
    <html><head><title>Subpage Architecture</title></head>
    <body><article><p>Detailed subpage content about tool calling.</p></article></body></html>
    """

    with respx.mock(assert_all_mocked=False) as mock_http:
        mock_http.get("https://example.com/mcp-spec").mock(
            return_value=Response(200, text=root_html, headers={"content-type": "text/html"})
        )
        mock_http.get("https://example.com/docs/guide.txt").mock(
            return_value=Response(
                200, content=b"Agent guide plain text", headers={"content-type": "text/plain"}
            )
        )
        mock_http.get("https://example.com/diagram.png").mock(
            return_value=Response(
                200, content=b"\x89PNG\r\n\x1a\nfake", headers={"content-type": "image/png"}
            )
        )
        mock_http.get("https://example.com/subpage-1").mock(
            return_value=Response(200, text=subpage_html, headers={"content-type": "text/html"})
        )

        crawl_resp = await client.post(
            f"/api/v1/projects/{pid}/storage/sources/{link_source_id}/crawl",
            headers=headers,
            json={
                "wait_for_crawl": True,
                "crawl_config": {
                    "level": "subpages",
                    "save_files": True,
                    "save_links": True,
                    "max_depth": 1,
                    "max_pages": 5,
                    "same_domain_only": True,
                },
            },
        )
        assert crawl_resp.status_code == 200, crawl_resp.text
        crawled = crawl_resp.json()
        assert crawled["crawl_enabled"] is True
        assert crawled["crawl_status"] == "ready"
        assert "composable patterns" in crawled["content_markdown"]
        assert len(crawled["crawled_files"]) == 2
        assert len(crawled["extracted_links"]) >= 3
        assert len(crawled["child_sources"]) == 1
        assert crawled["child_sources"][0]["parent_source_id"] == link_source_id

        # Download one of the crawled files attached to the source
        crawled_file_id = crawled["crawled_files"][0]["id"]
        dl_resp = await client.get(
            f"/api/v1/projects/{pid}/storage/sources/{link_source_id}/files/{crawled_file_id}/download",
            headers=headers,
        )
        assert dl_resp.status_code == 200
        assert dl_resp.headers["x-content-type-options"] == "nosniff"

        # Promote an external link to an independent source (link-only)
        ext_link = next(lnk for lnk in crawled["extracted_links"] if lnk["link_type"] == "external")
        promote_resp = await client.post(
            f"/api/v1/projects/{pid}/storage/sources/{link_source_id}/links/{ext_link['id']}/promote",
            headers=headers,
            json={"enable_crawl": False},
        )
        assert promote_resp.status_code == 201
        assert promote_resp.json()["url"] == "https://external.example.org/ref"
        assert promote_resp.json()["crawl_status"] == "none"


async def test_upload_file_and_build_citation(client: AsyncClient) -> None:
    """Verify file upload text extraction, download, and Markdown footnote citation generation."""
    u = await register_and_login(
        client, email="upuser@example.com", username="upuser", display_name="Upload User"
    )
    headers = u["headers"]
    assert isinstance(headers, dict)

    proj = await client.post("/api/v1/projects", headers=headers, json={"name": "Upload Proj"})
    pid = proj.json()["id"]

    up_resp = await client.post(
        f"/api/v1/projects/{pid}/storage/sources/upload",
        headers=headers,
        data={"title": "Design Notes", "source_published_at": "2025-05-01T00:00:00Z"},
        files={"file": ("notes.md", b"# Architecture\nPostgreSQL hybrid search.", "text/markdown")},
    )
    assert up_resp.status_code == 201
    src = up_resp.json()
    assert src["source_type"] == "file"
    assert "PostgreSQL hybrid search" in src["content_markdown"]
    assert src["source_published_at"].startswith("2025-05-01")

    cite_resp = await client.post(
        f"/api/v1/projects/{pid}/storage/sources/{src['id']}/citation",
        headers=headers,
        json={"excerpt": "PostgreSQL hybrid search.", "next_footnote_index": 1},
    )
    assert cite_resp.status_code == 200
    cite = cite_resp.json()
    assert cite["footnote_key"] == "1"
    assert f"[[source:{src['id']}|Design Notes]]" in cite["footnote_definition"]
    assert "2025-05-01" in cite["footnote_definition"]
