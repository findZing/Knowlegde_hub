/**
 * Add Storage Source Modal supporting 3 input modes:
 * 1. Web URL — with Optional Crawl Toggle (`OFF` = Link Only vs `ON` = Multi-level Crawl Settings)
 * 2. Upload File (multipart upload)
 * 3. Manual Snippet (Markdown text)
 */

"use client";

import React, { useState } from "react";
import { FileText, Globe, Upload } from "lucide-react";
import { useApp } from "@/context/app-context";
import { t } from "@/lib/i18n";
import { ColorPicker } from "@/components/ui/color-picker";
import { Modal } from "@/components/ui/modal";
import { ErrorBanner } from "@/components/ui/states";
import { storageApi } from "@/services/api";
import type { CrawlConfig, FolderNode, KanbanColumn, StorageSourceDetail } from "@/types/api";

interface AddSourceModalProps {
  open: boolean;
  onClose: () => void;
  projectId: string;
  folders: FolderNode[];
  columns: KanbanColumn[];
  defaultFolderId?: string | null;
  onCreated: (source: StorageSourceDetail) => Promise<void> | void;
}

function flattenFolders(nodes: FolderNode[], prefix = ""): Array<{ id: string; label: string }> {
  const out: Array<{ id: string; label: string }> = [];
  for (const n of nodes) {
    out.push({ id: n.id, label: `${prefix}${n.name}` });
    if (n.children.length > 0) {
      out.push(...flattenFolders(n.children, `${prefix}— `));
    }
  }
  return out;
}

/**
 * Modal dialog to add a Web URL (link-only or multi-level crawl), Upload File, or Snippet.
 */
export function AddSourceModal({
  open,
  onClose,
  projectId,
  folders,
  columns,
  defaultFolderId,
  onCreated,
}: AddSourceModalProps) {
  const { locale, runtimeLimits } = useApp();
  const maxCrawlDepthLimit = runtimeLimits?.crawler_max_depth;
  const maxCrawlPagesLimit = runtimeLimits?.crawler_max_pages;
  const [mode, setMode] = useState<"url" | "file" | "snippet">("url");

  // Common metadata
  const [title, setTitle] = useState("");
  const [url, setUrl] = useState("");
  const [author, setAuthor] = useState("");
  const [publishedAt, setPublishedAt] = useState("");
  const [contentMarkdown, setContentMarkdown] = useState("");
  const [folderId, setFolderId] = useState<string>(defaultFolderId || "");
  const [columnId, setColumnId] = useState<string>(columns[0]?.id || "");
  const [color, setColor] = useState("blue");
  const [file, setFile] = useState<File | null>(null);

  // Optional Crawl Toggle & Level Settings
  const [enableCrawl, setEnableCrawl] = useState(false);
  const [crawlLevel, setCrawlLevel] = useState<CrawlConfig["level"]>("page_with_assets");
  const [saveFiles, setSaveFiles] = useState(true);
  const [saveLinks, setSaveLinks] = useState(true);
  const [maxDepth, setMaxDepth] = useState(1);
  const [maxPages, setMaxPages] = useState(10);
  const [sameDomainOnly, setSameDomainOnly] = useState(true);
  const [useFallback, setUseFallback] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const flatFolders = flattenFolders(folders);

  const resetForm = () => {
    setTitle("");
    setUrl("");
    setAuthor("");
    setPublishedAt("");
    setContentMarkdown("");
    setFile(null);
    setEnableCrawl(false);
    setCrawlLevel("page_with_assets");
    setError(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const isoPublished = publishedAt ? new Date(publishedAt).toISOString() : null;
      const effectiveFolderId = folderId || null;
      const effectiveColumnId = columnId || columns[0]?.id || null;

      let created: StorageSourceDetail;
      if (mode === "file") {
        if (!file) {
          setError(locale === "vi" ? "Vui lòng chọn file tải lên." : "Please select a file.");
          setSubmitting(false);
          return;
        }
        created = await storageApi.uploadFile(projectId, {
          file,
          title: title.trim() || undefined,
          folder_id: effectiveFolderId,
          kanban_column_id: effectiveColumnId,
          source_published_at: isoPublished,
          color,
        });
      } else if (mode === "url") {
        created = await storageApi.createSource(projectId, {
          source_type: "url",
          url: url.trim(),
          title: title.trim() || undefined,
          author: author.trim() || undefined,
          source_published_at: isoPublished,
          folder_id: effectiveFolderId,
          kanban_column_id: effectiveColumnId,
          color,
          enable_crawl: enableCrawl,
          crawl_config: enableCrawl
            ? {
                level: crawlLevel,
                save_files: crawlLevel === "page_only" ? false : saveFiles,
                save_links: crawlLevel === "page_only" ? false : saveLinks,
                max_depth: crawlLevel === "subpages" ? maxDepth : 1,
                max_pages: crawlLevel === "subpages" ? maxPages : 1,
                same_domain_only: sameDomainOnly,
                use_fallback: useFallback,
              }
            : undefined,
        });
      } else {
        created = await storageApi.createSource(projectId, {
          source_type: "snippet",
          title: title.trim() || "Untitled Snippet",
          author: author.trim() || undefined,
          content_markdown: contentMarkdown,
          source_published_at: isoPublished,
          folder_id: effectiveFolderId,
          kanban_column_id: effectiveColumnId,
          color,
        });
      }

      resetForm();
      onClose();
      await onCreated(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create source.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t(locale, "addSource")}
      subtitle={
        locale === "vi"
          ? "Lưu đường link, crawl tài nguyên web theo cấp độ, tải tài liệu hoặc tạo ghi chú nguồn"
          : "Save a web link (optionally crawl assets & subpages), upload a document, or add a snippet"
      }
      maxWidthClass="max-w-xl"
    >
      <div className="space-y-4">
        {/* 3 Mode Tabs */}
        <div className="grid grid-cols-3 gap-1.5 rounded-[10px] border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-1 text-[12px]">
          {(
            [
              { key: "url", label: "Web URL", icon: Globe },
              { key: "file", label: locale === "vi" ? "Tải file" : "Upload File", icon: Upload },
              {
                key: "snippet",
                label: locale === "vi" ? "Ghi chú / Đoạn trích" : "Manual Snippet",
                icon: FileText,
              },
            ] as const
          ).map((tab) => {
            const Icon = tab.icon;
            const active = mode === tab.key;
            return (
              <button
                key={tab.key}
                type="button"
                onClick={() => {
                  setMode(tab.key);
                  setError(null);
                }}
                className={`inline-flex items-center justify-center gap-1.5 rounded-[7px] py-1.5 font-medium transition-colors ${
                  active
                    ? "bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {tab.label}
              </button>
            );
          })}
        </div>

        {error ? <ErrorBanner message={error} /> : null}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === "url" ? (
            <>
              <div>
                <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                  URL *
                </label>
                <input
                  type="url"
                  required
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  placeholder="https://example.com/research-paper"
                  className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px]"
                />
              </div>

              {/* Optional Web Crawl Toggle + Multi-Level Crawl Settings */}
              <div className="rounded-[10px] border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3.5">
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <p className="text-[13px] font-semibold text-[var(--text-primary)]">
                      {t(locale, "crawlUrlToggle")}
                    </p>
                    <p className="text-[11px] text-[var(--text-secondary)]">
                      {enableCrawl
                        ? locale === "vi"
                          ? "BẬT — Tải nội dung và lưu file/đường link theo mức độ chọn bên dưới."
                          : "ON — Fetch page content and store files, links, or subpages."
                        : locale === "vi"
                          ? "TẮT — Chỉ lưu đường link & metadata (Link Only), không crawl dữ liệu."
                          : "OFF — Save only the URL link & metadata without crawling."}
                    </p>
                  </div>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={enableCrawl}
                    onClick={() => setEnableCrawl((v) => !v)}
                    className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full border transition-colors ${
                      enableCrawl
                        ? "border-transparent bg-[var(--primary-bg)]"
                        : "border-[var(--border-strong)] bg-[var(--bg-muted)]"
                    }`}
                  >
                    <span
                      className={`inline-block h-4 w-4 transform rounded-full transition-transform ${
                        enableCrawl
                          ? "translate-x-5 bg-[var(--primary-fg)]"
                          : "translate-x-1 bg-[var(--text-muted)]"
                      }`}
                    />
                  </button>
                </div>

                {enableCrawl ? (
                  <div className="mt-3.5 space-y-3 border-t border-[var(--border-subtle)] pt-3.5">
                    <div>
                      <label className="mb-1.5 block text-[11px] font-bold uppercase tracking-[0.06em] text-[var(--text-muted)]">
                        {t(locale, "crawlLevel")}
                      </label>
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                        {(
                          [
                            {
                              key: "page_only",
                              title: t(locale, "levelPageOnly"),
                              desc: locale === "vi" ? "Chỉ Markdown trang này" : "Markdown text only",
                            },
                            {
                              key: "page_with_assets",
                              title: t(locale, "levelPageAssets"),
                              desc:
                                locale === "vi"
                                  ? "Nội dung + PDF/Ảnh + Links"
                                  : "Content + Files + Links",
                            },
                            {
                              key: "subpages",
                              title: t(locale, "levelSubpages"),
                              desc:
                                locale === "vi"
                                  ? "Crawl sâu các trang con"
                                  : "Deep crawl same-domain",
                            },
                          ] as const
                        ).map((opt) => {
                          const active = crawlLevel === opt.key;
                          return (
                            <button
                              key={opt.key}
                              type="button"
                              onClick={() => setCrawlLevel(opt.key)}
                              className={`rounded-[8px] border p-2.5 text-left transition-colors ${
                                active
                                  ? "border-[var(--text-primary)] bg-[var(--bg-canvas)] ring-1 ring-[var(--text-primary)]"
                                  : "border-[var(--border-subtle)] bg-[var(--bg-canvas)]/60 hover:border-[var(--border-strong)]"
                              }`}
                            >
                              <p className="text-[12px] font-semibold">{opt.title}</p>
                              <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">
                                {opt.desc}
                              </p>
                            </button>
                          );
                        })}
                      </div>
                    </div>

                    {crawlLevel !== "page_only" ? (
                      <div className="flex flex-wrap gap-4 text-[12px]">
                        <label className="inline-flex items-center gap-1.5">
                          <input
                            type="checkbox"
                            checked={saveFiles}
                            onChange={(e) => setSaveFiles(e.target.checked)}
                          />
                          {locale === "vi"
                            ? "Lưu file (PDF, docs, ảnh)"
                            : "Save files (PDF, docs, images)"}
                        </label>
                        <label className="inline-flex items-center gap-1.5">
                          <input
                            type="checkbox"
                            checked={saveLinks}
                            onChange={(e) => setSaveLinks(e.target.checked)}
                          />
                          {locale === "vi" ? "Lưu danh sách đường link" : "Save extracted links"}
                        </label>
                      </div>
                    ) : null}

                    {crawlLevel === "subpages" ? (
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="mb-1 block text-[11px] font-medium text-[var(--text-secondary)]">
                            {maxCrawlDepthLimit
                              ? `Max Depth (1–${maxCrawlDepthLimit})`
                              : "Max Depth"}
                          </label>
                          <input
                            type="number"
                            min={1}
                            max={maxCrawlDepthLimit}
                            value={maxDepth}
                            onChange={(e) => setMaxDepth(Number(e.target.value))}
                            className="w-full rounded-[7px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-2.5 py-1.5 text-[12px]"
                          />
                        </div>
                        <div>
                          <label className="mb-1 block text-[11px] font-medium text-[var(--text-secondary)]">
                            {maxCrawlPagesLimit
                              ? `Max Pages (1–${maxCrawlPagesLimit})`
                              : "Max Pages"}
                          </label>
                          <input
                            type="number"
                            min={1}
                            max={maxCrawlPagesLimit}
                            value={maxPages}
                            onChange={(e) => setMaxPages(Number(e.target.value))}
                            className="w-full rounded-[7px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-2.5 py-1.5 text-[12px]"
                          />
                        </div>
                      </div>
                    ) : null}

                    <div className="flex flex-wrap gap-4 text-[11px] text-[var(--text-secondary)]">
                      <label className="inline-flex items-center gap-1.5">
                        <input
                          type="checkbox"
                          checked={sameDomainOnly}
                          onChange={(e) => setSameDomainOnly(e.target.checked)}
                        />
                        Same domain only
                      </label>
                      <label className="inline-flex items-center gap-1.5">
                        <input
                          type="checkbox"
                          checked={useFallback}
                          onChange={(e) => setUseFallback(e.target.checked)}
                        />
                        Use JS fallback crawler
                      </label>
                    </div>
                  </div>
                ) : null}
              </div>
            </>
          ) : mode === "file" ? (
            <div>
              <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                {locale === "vi" ? "Chọn tài liệu (PDF, DOCX, MD, TXT, Ảnh)" : "Choose file"} *
              </label>
              <input
                type="file"
                required
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                className="w-full rounded-[8px] border border-dashed border-[var(--border-strong)] bg-[var(--bg-subtle)] p-3 text-[12px]"
              />
            </div>
          ) : (
            <div>
              <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                {locale === "vi" ? "Nội dung trích dẫn / ghi chú (Markdown)" : "Snippet Markdown"} *
              </label>
              <textarea
                rows={5}
                required
                value={contentMarkdown}
                onChange={(e) => setContentMarkdown(e.target.value)}
                placeholder="Paste excerpt, meeting transcript, or raw note..."
                className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] p-3 font-mono text-[12px]"
              />
            </div>
          )}

          {/* Shared Metadata Fields */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                {locale === "vi" ? "Tiêu đề (tùy chọn)" : "Title (optional)"}
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder={mode === "url" ? "Auto from page / URL" : "Source title"}
                className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-1.5 text-[13px]"
              />
            </div>
            <div>
              <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                {locale === "vi" ? "Thời gian nguồn (Source date)" : "Source published date"}
              </label>
              <input
                type="datetime-local"
                value={publishedAt}
                onChange={(e) => setPublishedAt(e.target.value)}
                className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-1.5 text-[12px]"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                {locale === "vi" ? "Thư mục" : "Folder"}
              </label>
              <select
                value={folderId}
                onChange={(e) => setFolderId(e.target.value)}
                className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-2.5 py-1.5 text-[12px]"
              >
                <option value="">{t(locale, "unfiled")}</option>
                {flatFolders.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                {locale === "vi" ? "Cột Kanban" : "Kanban Column"}
              </label>
              <select
                value={columnId}
                onChange={(e) => setColumnId(e.target.value)}
                className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-2.5 py-1.5 text-[12px]"
              >
                {columns.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-[12px] font-medium text-[var(--text-secondary)]">
              {locale === "vi" ? "Màu nhận diện" : "Accent color"}
            </label>
            <ColorPicker value={color} onChange={setColor} compact />
          </div>

          <div className="flex justify-end gap-2 border-t border-[var(--border-subtle)] pt-3">
            <button
              type="button"
              onClick={onClose}
              className="rounded-[8px] border border-[var(--border-strong)] px-3.5 py-1.5 text-[13px] font-medium hover:bg-[var(--bg-muted)]"
            >
              {t(locale, "cancel")}
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-[8px] bg-[var(--primary-bg)] px-4 py-1.5 text-[13px] font-semibold text-[var(--primary-fg)] hover:opacity-90 disabled:opacity-50"
            >
              {submitting
                ? t(locale, "loading")
                : mode === "url"
                  ? enableCrawl
                    ? t(locale, "addAndCrawl")
                    : t(locale, "saveLinkOnly")
                  : t(locale, "create")}
            </button>
          </div>
        </form>
      </div>
    </Modal>
  );
}
