/**
 * Storage Source Detail & Reader Drawer:
 * Dual timestamps, Configure & Crawl / Re-crawl panel, 3 sub-tabs (Content, Files, Links + Promote),
 * Copy Citation as Footnote `[^N]`, and Cited-by Articles list.
 */

"use client";

import React, { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Check,
  Clock,
  Copy,
  Download,
  ExternalLink,
  FileText,
  Globe,
  Link2,
  Plus,
  RefreshCw,
  Trash2,
  X,
} from "lucide-react";
import { useApp } from "@/context/app-context";
import { downloadAuthenticatedFile } from "@/lib/api-client";
import { formatBytes, formatDateTime } from "@/lib/format";
import { t } from "@/lib/i18n";
import { storageApi } from "@/services/api";
import type { CrawlConfig, StorageSourceDetail } from "@/types/api";

interface SourceDetailDrawerProps {
  projectId: string;
  source: StorageSourceDetail | null;
  canWrite: boolean;
  onClose: () => void;
  onRefreshSource: (sourceId: string) => Promise<void>;
  onListChanged: () => Promise<void>;
  onJumpToArticle: (articleId: string) => void;
}

/**
 * Slide-over detail drawer for inspecting a Storage source, crawled files, extracted links,
 * subpages, and generating Markdown footnote citations.
 */
export function SourceDetailDrawer({
  projectId,
  source,
  canWrite,
  onClose,
  onRefreshSource,
  onListChanged,
  onJumpToArticle,
}: SourceDetailDrawerProps) {
  const { locale, runtimeLimits } = useApp();
  const maxCrawlDepthLimit = runtimeLimits?.crawler_max_depth;
  const maxCrawlPagesLimit = runtimeLimits?.crawler_max_pages;
  const [subTab, setSubTab] = useState<"content" | "files" | "links">("content");
  const [showCrawlConfig, setShowCrawlConfig] = useState(false);
  const [crawlLevel, setCrawlLevel] = useState<CrawlConfig["level"]>("page_with_assets");
  const [maxDepth, setMaxDepth] = useState(1);
  const [maxPages, setMaxPages] = useState(10);
  const [crawling, setCrawling] = useState(false);
  const [copiedCitation, setCopiedCitation] = useState(false);
  const [promotingLinkId, setPromotingLinkId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  if (!source) return null;

  const handleTriggerCrawl = async () => {
    setCrawling(true);
    setActionError(null);
    try {
      await storageApi.triggerCrawl(projectId, source.id, {
        wait_for_crawl: true,
        crawl_config: {
          level: crawlLevel,
          save_files: crawlLevel !== "page_only",
          save_links: crawlLevel !== "page_only",
          max_depth: crawlLevel === "subpages" ? maxDepth : 1,
          max_pages: crawlLevel === "subpages" ? maxPages : 1,
          same_domain_only: true,
        },
      });
      setShowCrawlConfig(false);
      await onRefreshSource(source.id);
      await onListChanged();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Crawl failed.");
    } finally {
      setCrawling(false);
    }
  };

  const handleCopyCitation = async () => {
    try {
      const selected = window.getSelection()?.toString().trim() || undefined;
      const res = await storageApi.buildCitation(projectId, source.id, {
        excerpt: selected,
        next_footnote_index: 1,
      });
      await navigator.clipboard.writeText(res.combined_snippet);
      setCopiedCitation(true);
      setTimeout(() => setCopiedCitation(false), 1800);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Unable to copy citation.");
    }
  };

  const handlePromoteLink = async (linkId: string, enableCrawl: boolean) => {
    setPromotingLinkId(linkId);
    setActionError(null);
    try {
      await storageApi.promoteLink(projectId, source.id, linkId, {
        folder_id: source.folder_id,
        kanban_column_id: source.kanban_column_id,
        enable_crawl: enableCrawl,
      });
      await onRefreshSource(source.id);
      await onListChanged();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to save link as source.");
    } finally {
      setPromotingLinkId(null);
    }
  };

  const handleDelete = async () => {
    if (
      !window.confirm(
        locale === "vi"
          ? `Xóa nguồn "${source.title}" cùng toàn bộ file crawl liên quan?`
          : `Delete "${source.title}" and its crawled files/links?`,
      )
    ) {
      return;
    }
    await storageApi.deleteSource(projectId, source.id);
    onClose();
    await onListChanged();
  };

  return (
    <div className="flex h-full w-full max-w-[540px] shrink-0 flex-col border-l border-[var(--border-strong)] bg-[var(--bg-canvas)] shadow-xl">
      {/* Drawer Header */}
      <div className="flex items-start justify-between gap-3 border-b border-[var(--border-subtle)] px-5 py-4">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="rounded border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-1.5 py-0.5 font-mono text-[10px] uppercase">
              {source.source_type}
            </span>
            <span
              className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                source.crawl_status === "ready"
                  ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                  : source.crawl_status === "failed"
                    ? "bg-[var(--danger-bg)] text-[var(--danger)]"
                    : source.crawl_status === "crawling" || source.crawl_status === "pending"
                      ? "bg-amber-500/15 text-amber-700 dark:text-amber-300"
                      : "bg-[var(--bg-muted)] text-[var(--text-secondary)]"
              }`}
            >
              {source.crawl_status === "none" ? t(locale, "linkOnly") : source.crawl_status}
            </span>
          </div>
          <h2 className="mt-1.5 text-[16px] font-semibold leading-snug">{source.title}</h2>
          {source.url ? (
            <a
              href={source.url}
              target="_blank"
              rel="noreferrer"
              className="mt-1 inline-flex max-w-full items-center gap-1 truncate text-[12px] text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:underline"
            >
              <Globe className="h-3 w-3 shrink-0" />
              <span className="truncate">{source.url}</span>
              <ExternalLink className="h-3 w-3 shrink-0" />
            </a>
          ) : null}
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Dual Timestamps & Primary Actions */}
      <div className="border-b border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-5 py-3">
        <div className="grid grid-cols-2 gap-2 text-[11px]">
          <div className="flex items-center gap-1.5 text-[var(--text-secondary)]">
            <Clock className="h-3.5 w-3.5 text-[var(--text-muted)]" />
            <div>
              <p className="text-[10px] uppercase text-[var(--text-muted)]">
                {locale === "vi" ? "Thời gian nguồn" : "Source date"}
              </p>
              <p className="font-medium text-[var(--text-primary)]">
                {formatDateTime(source.source_published_at, locale)}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-1.5 text-[var(--text-secondary)]">
            <Clock className="h-3.5 w-3.5 text-[var(--text-muted)]" />
            <div>
              <p className="text-[10px] uppercase text-[var(--text-muted)]">
                {locale === "vi" ? "Thời gian tải lên" : "Uploaded"}
              </p>
              <p className="font-medium text-[var(--text-primary)]">
                {formatDateTime(source.uploaded_at, locale)}
              </p>
            </div>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleCopyCitation}
            className="inline-flex items-center gap-1.5 rounded-[7px] bg-[var(--primary-bg)] px-3 py-1.5 text-[12px] font-medium text-[var(--primary-fg)] hover:opacity-90"
          >
            {copiedCitation ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
            {copiedCitation ? "Copied [^1]" : t(locale, "copyCitation")}
          </button>

          {canWrite && source.source_type === "url" ? (
            <button
              type="button"
              onClick={() => setShowCrawlConfig((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-[7px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-1.5 text-[12px] font-medium hover:bg-[var(--bg-muted)]"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${crawling ? "animate-spin" : ""}`} />
              {source.crawl_status === "none"
                ? locale === "vi"
                  ? "Cấu hình & Crawl"
                  : "Configure & Crawl"
                : "Re-crawl"}
            </button>
          ) : null}

          {source.source_type === "file" ? (
            <button
              type="button"
              onClick={() =>
                downloadAuthenticatedFile(
                  `/projects/${projectId}/storage/sources/${source.id}/download`,
                  source.file_name || "download",
                )
              }
              className="inline-flex items-center gap-1.5 rounded-[7px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-1.5 text-[12px] font-medium hover:bg-[var(--bg-muted)]"
            >
              <Download className="h-3.5 w-3.5" />
              {source.file_name} ({formatBytes(source.file_size_bytes)})
            </button>
          ) : null}

          {canWrite ? (
            <button
              type="button"
              onClick={handleDelete}
              title={t(locale, "delete")}
              className="ml-auto rounded-[7px] p-1.5 text-[var(--text-muted)] hover:bg-[var(--danger-bg)] hover:text-[var(--danger)]"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          ) : null}
        </div>

        {/* Inline Crawl Level Configuration Panel */}
        {showCrawlConfig ? (
          <div className="mt-3 space-y-2.5 rounded-[9px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] p-3 text-[12px]">
            <p className="font-semibold">
              {locale === "vi" ? "Chọn mức độ Crawl cho URL này" : "Crawl Level Settings"}
            </p>
            <div className="grid grid-cols-3 gap-1.5">
              {(["page_only", "page_with_assets", "subpages"] as const).map((lvl) => (
                <button
                  key={lvl}
                  type="button"
                  onClick={() => setCrawlLevel(lvl)}
                  className={`rounded-[6px] border px-2 py-1.5 text-[11px] font-medium ${
                    crawlLevel === lvl
                      ? "border-[var(--text-primary)] bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                      : "border-[var(--border-subtle)] hover:bg-[var(--bg-muted)]"
                  }`}
                >
                  {lvl === "page_only"
                    ? "Page Only"
                    : lvl === "page_with_assets"
                      ? "Page + Files"
                      : "Subpages"}
                </button>
              ))}
            </div>
            {crawlLevel === "subpages" ? (
              <div className="grid grid-cols-2 gap-2">
                <label className="text-[11px]">
                  {maxCrawlDepthLimit ? `Max Depth (1–${maxCrawlDepthLimit})` : "Max Depth"}
                  <input
                    type="number"
                    min={1}
                    max={maxCrawlDepthLimit}
                    value={maxDepth}
                    onChange={(e) => setMaxDepth(Number(e.target.value))}
                    className="mt-0.5 w-full rounded border border-[var(--border-strong)] px-2 py-1"
                  />
                </label>
                <label className="text-[11px]">
                  {maxCrawlPagesLimit ? `Max Pages (1–${maxCrawlPagesLimit})` : "Max Pages"}
                  <input
                    type="number"
                    min={1}
                    max={maxCrawlPagesLimit}
                    value={maxPages}
                    onChange={(e) => setMaxPages(Number(e.target.value))}
                    className="mt-0.5 w-full rounded border border-[var(--border-strong)] px-2 py-1"
                  />
                </label>
              </div>
            ) : null}
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowCrawlConfig(false)}
                className="rounded px-2.5 py-1 text-[11px] hover:bg-[var(--bg-muted)]"
              >
                {t(locale, "cancel")}
              </button>
              <button
                type="button"
                disabled={crawling}
                onClick={handleTriggerCrawl}
                className="rounded bg-[var(--primary-bg)] px-3 py-1 text-[11px] font-semibold text-[var(--primary-fg)] disabled:opacity-50"
              >
                {crawling ? "Crawling..." : "Start Crawl"}
              </button>
            </div>
          </div>
        ) : null}

        {source.crawl_error ? (
          <p className="mt-2 rounded-[7px] border border-[var(--danger-border)] bg-[var(--danger-bg)] px-2.5 py-1.5 text-[11px] text-[var(--danger)]">
            Crawl error: {source.crawl_error}
          </p>
        ) : null}
        {actionError ? (
          <p className="mt-2 rounded-[7px] border border-[var(--danger-border)] bg-[var(--danger-bg)] px-2.5 py-1.5 text-[11px] text-[var(--danger)]">
            {actionError}
          </p>
        ) : null}
      </div>

      {/* 3 Sub-tabs: Content | Files (N) | Links (M) */}
      <div className="flex border-b border-[var(--border-subtle)] px-5 text-[12px]">
        {(
          [
            { key: "content", label: locale === "vi" ? "Nội dung" : "Content" },
            {
              key: "files",
              label: `${locale === "vi" ? "Files" : "Files"} (${source.crawled_files.length})`,
            },
            {
              key: "links",
              label: `Links (${source.extracted_links.length + source.child_sources.length})`,
            },
          ] as const
        ).map((tb) => (
          <button
            key={tb.key}
            type="button"
            onClick={() => setSubTab(tb.key)}
            className={`border-b-2 px-3 py-2.5 font-medium transition-colors ${
              subTab === tb.key
                ? "border-[var(--text-primary)] text-[var(--text-primary)]"
                : "border-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            {tb.label}
          </button>
        ))}
      </div>

      {/* Sub-tab Body */}
      <div className="flex-1 overflow-y-auto px-5 py-4">
        {subTab === "content" ? (
          source.content_markdown ? (
            <div className="kh-prose">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{source.content_markdown}</ReactMarkdown>
            </div>
          ) : (
            <div className="rounded-[10px] border border-dashed border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-6 text-center text-[12px] text-[var(--text-secondary)]">
              {source.crawl_status === "none"
                ? locale === "vi"
                  ? "Nguồn này đang ở chế độ Chỉ lưu link (Link Only). Bấm 'Cấu hình & Crawl' ở trên nếu bạn muốn tải nội dung, file và đường link từ URL."
                  : "This source is saved as Link Only. Click 'Configure & Crawl' above to fetch content, files, and links."
                : locale === "vi"
                  ? "Chưa có nội dung văn bản."
                  : "No extracted text content yet."}
            </div>
          )
        ) : subTab === "files" ? (
          source.crawled_files.length === 0 ? (
            <p className="py-6 text-center text-[12px] text-[var(--text-muted)]">
              {locale === "vi"
                ? "Chưa có file/tài liệu nào được crawl từ URL này."
                : "No crawled files stored for this source."}
            </p>
          ) : (
            <div className="space-y-2">
              {source.crawled_files.map((f) => (
                <div
                  key={f.id}
                  className="flex items-center justify-between gap-3 rounded-[9px] border border-[var(--border-subtle)] p-3"
                >
                  <div className="min-w-0">
                    <p className="truncate text-[13px] font-medium">{f.file_name}</p>
                    <p className="truncate text-[11px] text-[var(--text-muted)]">
                      {f.file_mime_type || "file"} · {formatBytes(f.file_size_bytes)}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => downloadAuthenticatedFile(f.download_url, f.file_name)}
                    className="inline-flex shrink-0 items-center gap-1 rounded-[7px] border border-[var(--border-strong)] px-2.5 py-1 text-[11px] font-medium hover:bg-[var(--bg-muted)]"
                  >
                    <Download className="h-3 w-3" />
                    Download
                  </button>
                </div>
              ))}
            </div>
          )
        ) : (
          <div className="space-y-4">
            {source.child_sources.length > 0 ? (
              <div>
                <p className="mb-2 text-[11px] font-bold uppercase tracking-[0.06em] text-[var(--text-muted)]">
                  Crawled Subpages ({source.child_sources.length})
                </p>
                <div className="space-y-1.5">
                  {source.child_sources.map((child) => (
                    <div
                      key={child.id}
                      className="rounded-[8px] border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3 py-2 text-[12px]"
                    >
                      <p className="font-medium">{child.title}</p>
                      <p className="truncate text-[11px] text-[var(--text-muted)]">{child.url}</p>
                    </div>
                  ))}
                </div>
              </div>
            ) : null}

            {source.extracted_links.length === 0 ? (
              <p className="py-6 text-center text-[12px] text-[var(--text-muted)]">
                {locale === "vi"
                  ? "Chưa có đường link trích xuất nào."
                  : "No extracted links found."}
              </p>
            ) : (
              <div className="space-y-2">
                {source.extracted_links.map((lnk) => (
                  <div
                    key={lnk.id}
                    className="flex items-start justify-between gap-2 rounded-[9px] border border-[var(--border-subtle)] p-2.5 text-[12px]"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-1.5">
                        <span className="rounded bg-[var(--bg-muted)] px-1.5 py-0.5 font-mono text-[9px] uppercase text-[var(--text-secondary)]">
                          {lnk.link_type}
                        </span>
                        <a
                          href={lnk.url}
                          target="_blank"
                          rel="noreferrer"
                          className="truncate font-medium hover:underline"
                        >
                          {lnk.anchor_text || lnk.url}
                        </a>
                      </div>
                      <p className="mt-0.5 truncate text-[11px] text-[var(--text-muted)]">
                        {lnk.url}
                      </p>
                    </div>
                    {canWrite && !lnk.child_source_id ? (
                      <button
                        type="button"
                        disabled={promotingLinkId === lnk.id}
                        onClick={() => handlePromoteLink(lnk.id, false)}
                        className="inline-flex shrink-0 items-center gap-1 rounded-[6px] border border-[var(--border-strong)] px-2 py-1 text-[11px] font-medium hover:bg-[var(--bg-muted)] disabled:opacity-50"
                      >
                        <Plus className="h-3 w-3" />
                        Save as Source
                      </button>
                    ) : lnk.child_source_id ? (
                      <span className="shrink-0 rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700 dark:text-emerald-300">
                        Saved
                      </span>
                    ) : null}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Cited by Articles Footer */}
      <div className="border-t border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-5 py-3">
        <p className="mb-1.5 flex items-center gap-1 text-[11px] font-bold uppercase tracking-[0.06em] text-[var(--text-muted)]">
          <Link2 className="h-3 w-3" />
          Cited by Articles ({source.cited_by_articles.length})
        </p>
        {source.cited_by_articles.length === 0 ? (
          <p className="text-[11px] text-[var(--text-muted)]">
            {locale === "vi" ? "Chưa có bài viết nào trích dẫn nguồn này." : "Not cited yet."}
          </p>
        ) : (
          <div className="flex flex-wrap gap-1.5">
            {source.cited_by_articles.map((c) => (
              <button
                key={`${c.article_id}-${c.footnote_key ?? ""}`}
                type="button"
                onClick={() => onJumpToArticle(c.article_id)}
                className="inline-flex items-center gap-1 rounded-[6px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1 text-[11px] font-medium hover:border-[var(--border-strong)]"
              >
                <FileText className="h-3 w-3 text-[var(--text-muted)]" />
                {c.title}
                {c.footnote_key ? (
                  <span className="font-mono text-[10px] text-[var(--text-muted)]">
                    [^{c.footnote_key}]
                  </span>
                ) : null}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
