"""Async web crawler with SSRF protection, multi-level crawling, and asset extraction."""

import asyncio
import io
import ipaddress
import json
import logging
import socket
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse
from uuid import UUID

import httpx
import trafilatura
from bs4 import BeautifulSoup
from docx import Document as DocxDocument
from pypdf import PdfReader
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.exceptions import SSRFBlockedError, ValidationError
from app.models.storage import StorageSource, StorageSourceFile, StorageSourceLink
from app.schemas.common import ActorSummary, CrawlConfigSchema
from app.services.file_storage_service import get_file_storage
from app.services.sse_bus import get_sse_bus

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class ExtractedPageData:
    """Structured content extracted from an HTML document."""

    title: str
    author: str | None
    summary: str | None
    content_markdown: str
    published_at: datetime | None
    favicon_url: str | None
    cover_image_url: str | None
    links: list[tuple[str, str | None, str]]  # (abs_url, anchor_text, link_type)
    asset_urls: list[tuple[str, str | None]]  # (abs_url, filename_hint)


def extract_text_from_file_bytes(content: bytes, extension: str) -> str:
    """Extract readable plain text/Markdown from uploaded or crawled documents.

    Intended to run inside `asyncio.to_thread` for CPU-bound PDF/DOCX parsing.

    Args:
        content: Raw file bytes.
        extension: Lowercase extension without dot (`pdf`, `docx`, `md`, `txt`, ...).

    Returns:
        str: Extracted UTF-8 text or empty string for pure binary images.
    """
    ext = extension.lower().lstrip(".")
    if ext in ("md", "txt", "csv", "json", "html", "htm"):
        return content.decode("utf-8", errors="replace").strip()
    if ext == "pdf":
        reader = PdfReader(io.BytesIO(content))
        parts: list[str] = []
        for page in reader.pages:
            text = page.extract_text() or ""
            if text.strip():
                parts.append(text.strip())
        return "\n\n".join(parts)
    if ext == "docx":
        doc = DocxDocument(io.BytesIO(content))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        return "\n\n".join(paragraphs)
    return ""


def _is_ip_blocked(ip_str: str) -> bool:
    """Check if an IP address belongs to loopback, private, link-local, or reserved ranges."""
    addr = ipaddress.ip_address(ip_str)
    return (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
    )


async def validate_url_ssrf(url: str, *, allow_private_networks: bool | None = None) -> str:
    """Validate HTTP(S) scheme and resolve DNS to block SSRF into internal networks.

    Args:
        url: Candidate URL string.
        allow_private_networks: Override flag; defaults to `CRAWLER_ALLOW_PRIVATE_NETWORKS`.

    Returns:
        str: Validated URL string.

    Raises:
        ValidationError: On unsupported URL scheme or missing hostname.
        SSRFBlockedError: If DNS fails or resolves to any non-public IP address.
    """
    settings = get_settings()
    allow_private = (
        settings.CRAWLER_ALLOW_PRIVATE_NETWORKS
        if allow_private_networks is None
        else allow_private_networks
    )
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValidationError("URL must start with http:// or https:// and include a valid host.")

    hostname = parsed.hostname
    if allow_private:
        return url.strip()

    try:
        # Check literal IP directly first
        ip_obj = ipaddress.ip_address(hostname)
        if _is_ip_blocked(str(ip_obj)):
            raise SSRFBlockedError(f"Blocked access to private or reserved IP '{hostname}'.")
        return url.strip()
    except ValueError:
        pass

    def _resolve() -> list[str]:
        infos = socket.getaddrinfo(
            hostname, parsed.port or (443 if parsed.scheme == "https" else 80)
        )
        return [str(info[4][0]) for info in infos if info[4]]

    try:
        ips = await asyncio.to_thread(_resolve)
    except OSError as exc:
        raise SSRFBlockedError(f"Unable to resolve hostname '{hostname}'.") from exc

    if not ips:
        raise SSRFBlockedError(f"No DNS records found for '{hostname}'.")

    for ip in ips:
        if _is_ip_blocked(ip):
            raise SSRFBlockedError(f"Host '{hostname}' resolves to blocked internal IP '{ip}'.")

    return url.strip()


def _parse_html_page(html: str, base_url: str) -> ExtractedPageData:
    """Extract clean Markdown, metadata, links, and downloadable assets from HTML."""
    settings = get_settings()
    allowed_asset_exts = settings.crawler_allowed_asset_extensions_set
    base_host = (urlparse(base_url).hostname or "").lower()

    meta_title: str | None = None
    author: str | None = None
    published_at: datetime | None = None
    content_md = ""

    raw_json = trafilatura.extract(
        html,
        url=base_url,
        output_format="json",
        include_links=True,
        include_images=True,
        with_metadata=True,
    )
    if raw_json:
        try:
            parsed_meta = json.loads(raw_json)
            meta_title = parsed_meta.get("title") or None
            author = parsed_meta.get("author") or None
            date_str = parsed_meta.get("date")
            if date_str:
                try:
                    published_at = datetime.fromisoformat(date_str).replace(tzinfo=UTC)
                except ValueError:
                    published_at = None
        except json.JSONDecodeError:
            pass

    extracted_md = trafilatura.extract(
        html,
        url=base_url,
        output_format="markdown",
        include_links=True,
        include_images=True,
    )
    if extracted_md:
        content_md = extracted_md.strip()

    soup = BeautifulSoup(html, "html.parser")
    if not meta_title and soup.title and soup.title.string:
        meta_title = soup.title.string.strip()
    if not content_md:
        # Fallback plain-text extraction from body when trafilatura yields empty
        body = soup.body or soup
        text_lines = [line.strip() for line in body.get_text("\n").splitlines() if line.strip()]
        content_md = "\n\n".join(text_lines)

    favicon_url: str | None = None
    icon_link = soup.find("link", rel=lambda r: r and "icon" in str(r).lower())
    if icon_link and icon_link.get("href"):
        favicon_url = urljoin(base_url, str(icon_link["href"]))

    cover_image_url: str | None = None
    og_img = soup.find("meta", attrs={"property": "og:image"})
    if og_img and og_img.get("content"):
        cover_image_url = urljoin(base_url, str(og_img["content"]))

    summary = None
    meta_desc = soup.find("meta", attrs={"name": "description"}) or soup.find(
        "meta", attrs={"property": "og:description"}
    )
    if meta_desc and meta_desc.get("content"):
        summary = str(meta_desc["content"]).strip()[:500]
    elif content_md:
        summary = content_md[:280].replace("\n", " ").strip()

    links: list[tuple[str, str | None, str]] = []
    seen_links: set[str] = set()
    asset_urls: list[tuple[str, str | None]] = []
    seen_assets: set[str] = set()

    for tag in soup.find_all("a", href=True):
        href = str(tag["href"]).strip()
        if not href or href.startswith(("#", "mailto:", "javascript:", "tel:")):
            continue
        abs_url = urljoin(base_url, href)
        parsed = urlparse(abs_url)
        if parsed.scheme not in ("http", "https"):
            continue
        ext = Path(parsed.path).suffix.lower().lstrip(".")
        anchor_text = tag.get_text(" ", strip=True)[:300] or None
        if ext and ext in allowed_asset_exts:
            if abs_url not in seen_assets:
                seen_assets.add(abs_url)
                asset_urls.append((abs_url, Path(parsed.path).name or None))
            if abs_url not in seen_links:
                seen_links.add(abs_url)
                links.append((abs_url, anchor_text, "asset"))
        else:
            if abs_url not in seen_links:
                seen_links.add(abs_url)
                link_type = (
                    "internal" if (parsed.hostname or "").lower() == base_host else "external"
                )
                links.append((abs_url, anchor_text, link_type))

    for img in soup.find_all("img", src=True):
        src = str(img["src"]).strip()
        if not src or src.startswith("data:"):
            continue
        abs_url = urljoin(base_url, src)
        parsed = urlparse(abs_url)
        if parsed.scheme not in ("http", "https"):
            continue
        ext = Path(parsed.path).suffix.lower().lstrip(".")
        if (not ext or ext in allowed_asset_exts) and abs_url not in seen_assets:
            seen_assets.add(abs_url)
            alt = str(img.get("alt") or "").strip()[:120] or Path(parsed.path).name or None
            asset_urls.append((abs_url, alt))

    title = (meta_title or base_url)[:300]
    return ExtractedPageData(
        title=title,
        author=author[:200] if author else None,
        summary=summary,
        content_markdown=content_md,
        published_at=published_at,
        favicon_url=favicon_url,
        cover_image_url=cover_image_url,
        links=links,
        asset_urls=asset_urls,
    )


async def _fetch_url_with_ssrf_checks(
    client: httpx.AsyncClient,
    url: str,
    *,
    max_bytes: int,
    max_redirects: int,
) -> tuple[str, bytes, str]:
    """Fetch a URL following redirects manually while re-validating SSRF on every hop."""
    current_url = url
    for _ in range(max_redirects + 1):
        await validate_url_ssrf(current_url)
        resp = await client.get(current_url, follow_redirects=False)
        if resp.is_redirect and resp.headers.get("location"):
            current_url = urljoin(current_url, resp.headers["location"])
            continue
        resp.raise_for_status()
        content = resp.content
        if len(content) > max_bytes:
            raise ValidationError(
                f"Response size ({len(content)} bytes) exceeds limit ({max_bytes} bytes)."
            )
        content_type = resp.headers.get("content-type", "application/octet-stream").split(";")[0]
        return current_url, content, content_type.strip().lower()
    raise ValidationError("Exceeded maximum HTTP redirects during crawl.")


async def _try_fallback_markdown(client: httpx.AsyncClient, url: str) -> str | None:
    """Invoke optional Jina or Firecrawl fallback provider configured in `.env`."""
    settings = get_settings()
    provider = settings.CRAWLER_FALLBACK_PROVIDER.strip().lower()
    if provider == "none" or not provider:
        return None
    base = settings.CRAWLER_FALLBACK_BASE_URL.strip().rstrip("/")
    if not base:
        logger.warning(
            "Fallback crawler provider '%s' enabled without CRAWLER_FALLBACK_BASE_URL in .env",
            provider,
        )
        return None
    if provider == "jina":
        headers: dict[str, str] = {}
        if settings.CRAWLER_FALLBACK_API_KEY:
            headers["Authorization"] = f"Bearer {settings.CRAWLER_FALLBACK_API_KEY}"
        resp = await client.get(f"{base}/{url}", headers=headers)
        if resp.status_code == 200 and resp.text.strip():
            return resp.text.strip()
    elif provider == "firecrawl":
        headers = {"Authorization": f"Bearer {settings.CRAWLER_FALLBACK_API_KEY}"}
        resp = await client.post(
            f"{base}/scrape",
            json={"url": url, "formats": ["markdown"]},
            headers=headers,
        )
        if resp.status_code == 200:
            md = (resp.json().get("data") or {}).get("markdown")
            if isinstance(md, str) and md.strip():
                return md.strip()
    return None


def clamp_crawl_config(config: CrawlConfigSchema) -> CrawlConfigSchema:
    """Clamp user-supplied crawl settings against `.env` safety limits."""
    settings = get_settings()
    return CrawlConfigSchema(
        level=config.level,
        save_files=config.save_files,
        save_links=config.save_links,
        max_depth=min(max(1, config.max_depth), settings.CRAWLER_MAX_DEPTH),
        max_pages=min(max(1, config.max_pages), settings.CRAWLER_MAX_PAGES),
        same_domain_only=config.same_domain_only,
        use_fallback=config.use_fallback,
    )


class CrawlerService:
    """Execute multi-level URL crawls and persist page content, files, links, and subpages."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def execute_crawl(
        self,
        source_id: UUID,
        raw_config: CrawlConfigSchema | dict[str, Any] | None = None,
        *,
        actor_summary: ActorSummary | None = None,
    ) -> StorageSource:
        """Run crawl synchronously within the current async session.

        Args:
            source_id: Target URL StorageSource UUID.
            raw_config: Optional CrawlConfig override.
            actor_summary: Optional actor summary for SSE broadcast.

        Returns:
            StorageSource: Updated source after crawl completion or failure.
        """
        source = await self.session.get(StorageSource, source_id)
        if source is None or source.source_type != "url" or not source.url:
            raise ValidationError("Crawl can only run on an existing URL source.")

        cfg_model = (
            raw_config
            if isinstance(raw_config, CrawlConfigSchema)
            else CrawlConfigSchema.model_validate(raw_config or source.crawl_config or {})
        )
        config = clamp_crawl_config(cfg_model)
        source.crawl_enabled = True
        source.crawl_config = config.model_dump()
        source.crawl_status = "crawling"
        source.crawl_error = None
        await self.session.commit()

        await get_sse_bus().publish(
            project_id=source.project_id,
            event_name="source.crawl_status",
            entity_type="source",
            entity_id=source.id,
            actor=actor_summary,
            extra={"crawl_status": "crawling"},
        )

        settings = get_settings()
        headers = {"User-Agent": settings.CRAWLER_USER_AGENT}
        storage_backend = get_file_storage()

        try:
            async with httpx.AsyncClient(
                timeout=float(settings.CRAWLER_TIMEOUT_SECONDS),
                headers=headers,
            ) as client:
                final_url, body, content_type = await _fetch_url_with_ssrf_checks(
                    client,
                    source.url,
                    max_bytes=settings.CRAWLER_MAX_BYTES,
                    max_redirects=settings.CRAWLER_MAX_REDIRECTS,
                )

                # Clear previous crawl artifacts on re-crawl
                await self.session.execute(
                    delete(StorageSourceLink).where(StorageSourceLink.source_id == source.id)
                )
                old_files = list(
                    (
                        await self.session.scalars(
                            select(StorageSourceFile).where(
                                StorageSourceFile.source_id == source.id
                            )
                        )
                    ).all()
                )
                for old_f in old_files:
                    await storage_backend.delete_key(old_f.file_storage_key)
                await self.session.execute(
                    delete(StorageSourceFile).where(StorageSourceFile.source_id == source.id)
                )
                await self.session.execute(
                    delete(StorageSource).where(StorageSource.parent_source_id == source.id)
                )

                provider_used = "trafilatura"
                extracted = await self._extract_by_content_type(
                    final_url=final_url,
                    body=body,
                    content_type=content_type,
                    client=client,
                    use_fallback=config.use_fallback,
                )
                if not extracted.content_markdown and config.use_fallback:
                    fb_md = await _try_fallback_markdown(client, final_url)
                    if fb_md:
                        extracted.content_markdown = fb_md
                        provider_used = settings.CRAWLER_FALLBACK_PROVIDER

                # Update root source
                if source.title == source.url or not source.title.strip():
                    source.title = extracted.title
                elif extracted.title and source.title == (urlparse(source.url).hostname or ""):
                    source.title = extracted.title
                elif extracted.title and not source.title:
                    source.title = extracted.title
                else:
                    # Keep user-provided title unless it defaulted to URL; update if auto-titled
                    if source.title == source.url:
                        source.title = extracted.title

                source.author = source.author or extracted.author
                source.summary = source.summary or extracted.summary
                source.content_markdown = extracted.content_markdown
                source.favicon_url = extracted.favicon_url
                source.cover_image_url = extracted.cover_image_url
                if source.source_published_at is None and extracted.published_at is not None:
                    source.source_published_at = extracted.published_at

                saved_links_map: dict[str, StorageSourceLink] = {}
                if config.level in ("page_with_assets", "subpages") and config.save_links:
                    for link_url, anchor_text, link_type in extracted.links[:200]:
                        link_row = StorageSourceLink(
                            source_id=source.id,
                            url=link_url,
                            anchor_text=anchor_text,
                            link_type=link_type,
                            depth=1,
                        )
                        self.session.add(link_row)
                        saved_links_map[link_url] = link_row

                files_count = 0
                if config.level in ("page_with_assets", "subpages") and config.save_files:
                    files_count = await self._download_source_assets(
                        client=client,
                        source=source,
                        asset_urls=extracted.asset_urls,
                    )

                subpages_count = 0
                if config.level == "subpages":
                    subpages_count = await self._crawl_subpages(
                        client=client,
                        root_source=source,
                        initial_links=extracted.links,
                        saved_links_map=saved_links_map,
                        config=config,
                    )

                source.crawl_status = "ready"
                source.crawl_provider = provider_used
                source.crawled_at = datetime.now(UTC)
                source.crawl_error = None
                await self.session.commit()
                await self.session.refresh(source)

                await get_sse_bus().publish(
                    project_id=source.project_id,
                    event_name="source.crawl_status",
                    entity_type="source",
                    entity_id=source.id,
                    actor=actor_summary,
                    extra={
                        "crawl_status": "ready",
                        "files_count": files_count,
                        "links_count": len(saved_links_map),
                        "subpages_count": subpages_count,
                    },
                )
                return source

        except Exception as exc:
            logger.warning("Crawl failed for source %s (%s): %s", source.id, source.url, exc)
            source.crawl_status = "failed"
            source.crawl_error = str(exc)[:1000]
            await self.session.commit()
            await self.session.refresh(source)
            await get_sse_bus().publish(
                project_id=source.project_id,
                event_name="source.crawl_status",
                entity_type="source",
                entity_id=source.id,
                actor=actor_summary,
                extra={"crawl_status": "failed", "crawl_error": source.crawl_error},
            )
            return source

    async def _extract_by_content_type(
        self,
        *,
        final_url: str,
        body: bytes,
        content_type: str,
        client: httpx.AsyncClient,
        use_fallback: bool,
    ) -> ExtractedPageData:
        """Extract structured page content from HTML, plain text, or direct PDF URLs."""
        if "pdf" in content_type or final_url.lower().endswith(".pdf"):
            text = await asyncio.to_thread(extract_text_from_file_bytes, body, "pdf")
            fname = Path(urlparse(final_url).path).name or final_url
            return ExtractedPageData(
                title=fname[:300],
                author=None,
                summary=text[:280] if text else None,
                content_markdown=text,
                published_at=None,
                favicon_url=None,
                cover_image_url=None,
                links=[],
                asset_urls=[(final_url, fname)],
            )

        if content_type.startswith("text/plain") or final_url.lower().endswith((".md", ".txt")):
            text = body.decode("utf-8", errors="replace").strip()
            return ExtractedPageData(
                title=Path(urlparse(final_url).path).name or final_url,
                author=None,
                summary=text[:280] if text else None,
                content_markdown=text,
                published_at=None,
                favicon_url=None,
                cover_image_url=None,
                links=[],
                asset_urls=[],
            )

        html = body.decode("utf-8", errors="replace")
        return await asyncio.to_thread(_parse_html_page, html, final_url)

    async def _download_source_assets(
        self,
        *,
        client: httpx.AsyncClient,
        source: StorageSource,
        asset_urls: list[tuple[str, str | None]],
    ) -> int:
        """Download valid assets (PDF, DOCX, images, docs) and attach to `source`."""
        settings = get_settings()
        storage_backend = get_file_storage()
        saved = 0

        for asset_url, name_hint in asset_urls:
            if saved >= settings.CRAWLER_MAX_FILES_PER_SOURCE:
                break
            try:
                resolved_url, content, mime = await _fetch_url_with_ssrf_checks(
                    client,
                    asset_url,
                    max_bytes=settings.CRAWLER_MAX_FILE_BYTES,
                    max_redirects=settings.CRAWLER_MAX_REDIRECTS,
                )
            except Exception as exc:
                logger.debug("Skipping asset %s: %s", asset_url, exc)
                continue

            parsed_path = Path(urlparse(resolved_url).path)
            ext = parsed_path.suffix.lower().lstrip(".")
            if not ext and "png" in mime:
                ext = "png"
            elif not ext and "jpeg" in mime:
                ext = "jpg"
            elif not ext and "pdf" in mime:
                ext = "pdf"
            elif not ext and "svg" in mime:
                ext = "svg"
            if ext not in settings.crawler_allowed_asset_extensions_set:
                continue

            file_name = parsed_path.name or (name_hint or f"asset.{ext}")
            key = await storage_backend.save_bytes(content, subdir="crawl_assets", extension=ext)
            extracted_text = await asyncio.to_thread(extract_text_from_file_bytes, content, ext)

            self.session.add(
                StorageSourceFile(
                    source_id=source.id,
                    original_url=resolved_url,
                    file_storage_key=key,
                    file_name=file_name[:255],
                    file_mime_type=mime[:120],
                    file_size_bytes=len(content),
                    extracted_text=extracted_text or None,
                )
            )
            saved += 1
        return saved

    async def _crawl_subpages(
        self,
        *,
        client: httpx.AsyncClient,
        root_source: StorageSource,
        initial_links: list[tuple[str, str | None, str]],
        saved_links_map: dict[str, StorageSourceLink],
        config: CrawlConfigSchema,
    ) -> int:
        """BFS crawl discovered links up to `max_depth` and `max_pages`."""
        settings = get_settings()
        root_host = (urlparse(root_source.url or "").hostname or "").lower()
        visited: set[str] = {root_source.url or ""}
        queue: deque[tuple[str, int]] = deque()

        for link_url, _, link_type in initial_links:
            if link_type == "asset":
                continue
            if config.same_domain_only and (urlparse(link_url).hostname or "").lower() != root_host:
                continue
            if link_url not in visited:
                visited.add(link_url)
                queue.append((link_url, 1))

        created = 0
        while queue and created < config.max_pages:
            target_url, depth = queue.popleft()
            if depth > config.max_depth:
                continue
            try:
                final_url, body, content_type = await _fetch_url_with_ssrf_checks(
                    client,
                    target_url,
                    max_bytes=settings.CRAWLER_MAX_BYTES,
                    max_redirects=settings.CRAWLER_MAX_REDIRECTS,
                )
                page_data = await self._extract_by_content_type(
                    final_url=final_url,
                    body=body,
                    content_type=content_type,
                    client=client,
                    use_fallback=config.use_fallback,
                )
            except Exception as exc:
                logger.debug("Subpage crawl skipped for %s: %s", target_url, exc)
                continue

            child = StorageSource(
                project_id=root_source.project_id,
                folder_id=root_source.folder_id,
                kanban_column_id=root_source.kanban_column_id,
                parent_source_id=root_source.id,
                source_type="url",
                title=page_data.title,
                url=final_url,
                author=page_data.author,
                summary=page_data.summary,
                content_markdown=page_data.content_markdown,
                color=root_source.color,
                source_published_at=page_data.published_at,
                crawl_enabled=True,
                crawl_config=config.model_dump(),
                crawl_status="ready",
                crawl_provider="trafilatura",
                crawled_at=datetime.now(UTC),
                created_by_user_id=root_source.created_by_user_id,
                created_by_bot_id=root_source.created_by_bot_id,
            )
            self.session.add(child)
            await self.session.flush()
            created += 1

            if target_url in saved_links_map:
                saved_links_map[target_url].child_source_id = child.id

            if depth < config.max_depth:
                for next_url, _, next_type in page_data.links:
                    if next_type == "asset":
                        continue
                    if (
                        config.same_domain_only
                        and (urlparse(next_url).hostname or "").lower() != root_host
                    ):
                        continue
                    if next_url not in visited:
                        visited.add(next_url)
                        queue.append((next_url, depth + 1))

        return created


async def run_background_crawl(
    source_id: UUID,
    config_dict: dict[str, Any],
    actor_summary: ActorSummary | None = None,
) -> None:
    """Background task entrypoint opening a fresh DB session to crawl a source."""
    session_factory = get_session_factory()
    async with session_factory() as session:
        crawler = CrawlerService(session)
        await crawler.execute_crawl(source_id, config_dict, actor_summary=actor_summary)
