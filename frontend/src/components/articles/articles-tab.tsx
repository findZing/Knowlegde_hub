/**
 * Project Tab 3 — Hệ thống Bài viết (`Articles`):
 * - Level-2 Folder Sidebar + nested Article List
 * - 1) Markdown Editor with Toolbar, Image Upload/Paste, `[[` Cross-Project Link Autocomplete & Auto-save
 * - 2) Real-time Synchronized Live Preview & Footnotes
 * - 3) Collapsible Right Panel (`Graph` Obsidian Local/Global | `Links & Footnotes` | `Quick Sources Picker`)
 * - Revisions History & One-Click Restore modal
 */

"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Bold,
  Bot,
  CheckSquare,
  Code,
  Columns2,
  Database,
  Eye,
  FilePlus2,
  FileText,
  GitBranch,
  Heading2,
  History,
  ImagePlus,
  Italic,
  Link2,
  List,
  Lock,
  PanelRightClose,
  PanelRightOpen,
  Quote,
  RotateCcw,
  Save,
  Search,
  Sparkles,
  Trash2,
} from "lucide-react";
import { useApp } from "@/context/app-context";
import { resolveAccentStyle } from "@/lib/colors";
import { formatDateTime } from "@/lib/format";
import { t } from "@/lib/i18n";
import { FolderSidebar, type FolderFilterValue } from "@/components/folders/folder-sidebar";
import { KnowledgeGraph } from "@/components/graph/knowledge-graph";
import { MarkdownPreview } from "@/components/articles/markdown-preview";
import { ColorPicker } from "@/components/ui/color-picker";
import { Modal } from "@/components/ui/modal";
import { EmptyState, ErrorBanner, LoadingSkeleton } from "@/components/ui/states";
import { articlesApi, foldersApi, searchApi, storageApi } from "@/services/api";
import type {
  ArticleDetail,
  ArticleRevision,
  ArticleSummary,
  FolderNode,
  GraphNodeDTO,
  GraphPayload,
  SearchHit,
  StorageSourceSummary,
} from "@/types/api";

interface ArticlesTabProps {
  projectId: string;
  canWrite: boolean;
  initialOpenNew?: boolean;
  initialArticleId?: string | null;
  sseVersion: number;
  onJumpToSource: (sourceId: string) => void;
  onJumpCrossProjectArticle: (projectId: string, articleId: string) => void;
}

/**
 * Complete Obsidian-inspired Articles authoring, live preview, citation, and graph workspace.
 */
export function ArticlesTab({
  projectId,
  canWrite,
  initialOpenNew = false,
  initialArticleId = null,
  sseVersion,
  onJumpToSource,
  onJumpCrossProjectArticle,
}: ArticlesTabProps) {
  const { isDark, locale } = useApp();

  const [folders, setFolders] = useState<FolderNode[]>([]);
  const [articles, setArticles] = useState<ArticleSummary[]>([]);
  const [selectedFolder, setSelectedFolder] = useState<FolderFilterValue>("all");
  const [activeArticle, setActiveArticle] = useState<ArticleDetail | null>(null);

  // Editor draft state
  const [titleDraft, setTitleDraft] = useState("");
  const [markdownDraft, setMarkdownDraft] = useState("");
  const [colorDraft, setColorDraft] = useState("neutral");
  const [saveState, setSaveState] = useState<"saved" | "saving" | "dirty">("saved");
  const [viewMode, setViewMode] = useState<"split" | "editor" | "preview">("split");

  // Right Panel (`Graph` | `Links & Footnotes` | `Sources`)
  const [rightOpen, setRightOpen] = useState(true);
  const [rightTab, setRightTab] = useState<"graph" | "links" | "sources">("graph");
  const [graphScope, setGraphScope] = useState<"local" | "global">("local");
  const [graphDepth, setGraphDepth] = useState(2);
  const [includeSources, setIncludeSources] = useState(true);
  const [includeCrossProject, setIncludeCrossProject] = useState(true);
  const [graphData, setGraphData] = useState<GraphPayload>({ nodes: [], edges: [] });

  // Quick Sources Picker
  const [quickSources, setQuickSources] = useState<StorageSourceSummary[]>([]);
  const [quickSourceQ, setQuickSourceQ] = useState("");

  // `[[` Link Picker Modal
  const [linkPickerOpen, setLinkPickerOpen] = useState(false);
  const [linkScope, setLinkScope] = useState<"current_project" | "my_projects" | "shared">(
    "current_project",
  );
  const [linkQuery, setLinkQuery] = useState("");
  const [linkHits, setLinkHits] = useState<SearchHit[]>([]);

  // Revisions modal
  const [revisionsOpen, setRevisionsOpen] = useState(false);
  const [revisions, setRevisions] = useState<ArticleRevision[]>([]);

  // New Article modal
  const [createOpen, setCreateOpen] = useState(initialOpenNew);
  const [newTitle, setNewTitle] = useState("");
  const [newColor, setNewColor] = useState("blue");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const editorRef = useRef<HTMLTextAreaElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const autoSaveTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const loadList = useCallback(async () => {
    setError(null);
    try {
      const folderParam =
        selectedFolder === "all" || selectedFolder === "pinned" ? undefined : selectedFolder;
      const [fTree, aRes] = await Promise.all([
        foldersApi.list(projectId, "articles"),
        articlesApi.list(projectId, {
          folder_id: folderParam,
          pinned_only: selectedFolder === "pinned" ? true : undefined,
          limit: 100,
        }),
      ]);
      setFolders(fTree);
      setArticles(aRes.items);
      return aRes.items;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load articles.");
      return [];
    } finally {
      setLoading(false);
    }
  }, [projectId, selectedFolder]);

  const loadGraph = useCallback(
    async (articleId: string | null) => {
      try {
        if (graphScope === "local" && articleId) {
          const g = await articlesApi.localGraph(projectId, articleId, {
            depth: graphDepth,
            include_sources: includeSources,
            include_cross_project: includeCrossProject,
          });
          setGraphData(g);
        } else {
          const g = await articlesApi.globalGraph(projectId, {
            include_sources: includeSources,
            include_cross_project: includeCrossProject,
          });
          setGraphData(g);
        }
      } catch {
        setGraphData({ nodes: [], edges: [] });
      }
    },
    [projectId, graphScope, graphDepth, includeSources, includeCrossProject],
  );

  const openArticle = useCallback(
    async (articleId: string) => {
      try {
        const detail = await articlesApi.get(projectId, articleId);
        setActiveArticle(detail);
        setTitleDraft(detail.title);
        setMarkdownDraft(detail.content_markdown);
        setColorDraft(detail.color || "neutral");
        setSaveState("saved");
        await loadGraph(detail.id);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to open article.");
      }
    },
    [projectId, loadGraph],
  );

  useEffect(() => {
    void loadList().then((items) => {
      if (initialArticleId) {
        void openArticle(initialArticleId);
      } else if (!activeArticle && items.length > 0) {
        void openArticle(items[0].id);
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loadList, sseVersion]);

  useEffect(() => {
    if (initialArticleId) {
      void openArticle(initialArticleId);
    }
  }, [initialArticleId, openArticle]);

  useEffect(() => {
    void loadGraph(activeArticle?.id ?? null);
  }, [loadGraph, activeArticle?.id]);

  // Load quick Storage sources when Sources tab is open
  useEffect(() => {
    if (rightTab !== "sources") return;
    storageApi
      .listSources(projectId, { q: quickSourceQ.trim() || undefined, limit: 30 })
      .then((res) => setQuickSources(res.items))
      .catch(() => setQuickSources([]));
  }, [projectId, rightTab, quickSourceQ]);

  // Search for `[[` link autocomplete modal
  useEffect(() => {
    if (!linkPickerOpen) return;
    const timer = setTimeout(async () => {
      try {
        const res = await searchApi.search({
          q: linkQuery.trim() || "a",
          scope: linkScope,
          project_id: projectId,
          types: "article,source",
          limit: 20,
        });
        setLinkHits(res.items);
      } catch {
        setLinkHits([]);
      }
    }, 150);
    return () => clearTimeout(timer);
  }, [linkPickerOpen, linkQuery, linkScope, projectId]);

  const persistArticle = useCallback(
    async (
      articleId: string,
      title: string,
      markdown: string,
      color: string,
      createRevision = false,
    ) => {
      if (!canWrite) return;
      setSaveState("saving");
      try {
        const updated = await articlesApi.update(projectId, articleId, {
          title: title.trim() || "Untitled",
          content_markdown: markdown,
          color,
          create_revision: createRevision,
          change_summary: createRevision ? "Manual snapshot" : undefined,
        });
        setActiveArticle(updated);
        setSaveState("saved");
        setArticles((prev) =>
          prev.map((a) =>
            a.id === updated.id
              ? { ...a, title: updated.title, color: updated.color, version: updated.version }
              : a,
          ),
        );
        await loadGraph(updated.id);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to save article.");
        setSaveState("dirty");
      }
    },
    [canWrite, projectId, loadGraph],
  );

  const scheduleAutoSave = (nextTitle: string, nextMarkdown: string, nextColor: string) => {
    if (!activeArticle || !canWrite) return;
    setSaveState("dirty");
    if (autoSaveTimerRef.current) clearTimeout(autoSaveTimerRef.current);
    const id = activeArticle.id;
    autoSaveTimerRef.current = setTimeout(() => {
      void persistArticle(id, nextTitle, nextMarkdown, nextColor, false);
    }, 750);
  };

  useEffect(() => {
    return () => {
      if (autoSaveTimerRef.current) clearTimeout(autoSaveTimerRef.current);
    };
  }, []);

  const insertAtCursor = (snippet: string, replacePreviousDoubleBracket = false) => {
    const el = editorRef.current;
    let next = markdownDraft;
    if (el) {
      let start = el.selectionStart;
      const end = el.selectionEnd;
      if (replacePreviousDoubleBracket && start >= 2 && next.slice(start - 2, start) === "[[") {
        start -= 2;
      }
      next = `${next.slice(0, start)}${snippet}${next.slice(end)}`;
      setMarkdownDraft(next);
      scheduleAutoSave(titleDraft, next, colorDraft);
      setTimeout(() => {
        el.focus();
        const pos = start + snippet.length;
        el.setSelectionRange(pos, pos);
      }, 20);
    } else {
      next = `${next}\n${snippet}`;
      setMarkdownDraft(next);
      scheduleAutoSave(titleDraft, next, colorDraft);
    }
  };

  const handleImageUpload = async (file: File) => {
    if (!canWrite) return;
    try {
      const asset = await articlesApi.uploadMedia(projectId, file);
      insertAtCursor(`\n![${asset.file_name}](${asset.url})\n`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Image upload failed.");
    }
  };

  const handleInsertSourceCitation = async (source: StorageSourceSummary) => {
    const existingCount = (markdownDraft.match(/^\[\^[^\]]+\]:/gm) || []).length;
    const nextIdx = existingCount + 1;
    try {
      const res = await storageApi.buildCitation(projectId, source.id, {
        next_footnote_index: nextIdx,
      });
      const updated = `${markdownDraft.trimEnd()}\n\n${res.inline_markdown}\n\n${res.footnote_definition}\n`;
      setMarkdownDraft(updated);
      scheduleAutoSave(titleDraft, updated, colorDraft);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to insert citation.");
    }
  };

  const handleCreateArticle = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    try {
      const created = await articlesApi.create(projectId, {
        title: newTitle.trim(),
        folder_id:
          selectedFolder !== "all" && selectedFolder !== "pinned" && selectedFolder !== "unfiled"
            ? selectedFolder
            : null,
        color: newColor,
        content_markdown: `# ${newTitle.trim()}\n\n`,
      });
      setNewTitle("");
      setCreateOpen(false);
      await loadList();
      setActiveArticle(created);
      setTitleDraft(created.title);
      setMarkdownDraft(created.content_markdown);
      setColorDraft(created.color || "neutral");
      setSaveState("saved");
      await loadGraph(created.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create article.");
    }
  };

  const handleDeleteArticle = async () => {
    if (!activeArticle) return;
    if (
      !window.confirm(
        locale === "vi"
          ? `Xóa bài viết "${activeArticle.title}"?`
          : `Delete article "${activeArticle.title}"?`,
      )
    ) {
      return;
    }
    await articlesApi.delete(projectId, activeArticle.id);
    setActiveArticle(null);
    const items = await loadList();
    if (items.length > 0) {
      await openArticle(items[0].id);
    }
  };

  const openRevisionsModal = async () => {
    if (!activeArticle) return;
    setRevisionsOpen(true);
    try {
      const list = await articlesApi.listRevisions(projectId, activeArticle.id);
      setRevisions(list);
    } catch {
      setRevisions([]);
    }
  };

  const handleGraphNodeClick = (node: GraphNodeDTO) => {
    if (node.status !== "valid") return;
    if (node.node_type === "source") {
      onJumpToSource(node.id);
    } else if (node.is_cross_project && node.project_id && node.project_id !== projectId) {
      onJumpCrossProjectArticle(node.project_id, node.id);
    } else {
      void openArticle(node.id);
    }
  };

  return (
    <div className="flex h-full overflow-hidden">
      {/* Level-2 Folder Sidebar + Article List below */}
      <FolderSidebar
        projectId={projectId}
        module="articles"
        folders={folders}
        selectedFolder={selectedFolder}
        onSelectFolder={setSelectedFolder}
        onFoldersChanged={loadList}
        canWrite={canWrite}
      >
        <div className="mb-2 flex items-center justify-between px-1">
          <span className="text-[10px] font-bold uppercase tracking-[0.06em] text-[var(--text-muted)]">
            {t(locale, "articles")} ({articles.length})
          </span>
          {canWrite ? (
            <button
              type="button"
              onClick={() => setCreateOpen(true)}
              title={t(locale, "newArticle")}
              className="rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
            >
              <FilePlus2 className="h-3.5 w-3.5" />
            </button>
          ) : null}
        </div>
        <div className="space-y-0.5">
          {articles.map((art) => {
            const active = activeArticle?.id === art.id;
            const accent = resolveAccentStyle(art.color, isDark);
            return (
              <button
                key={art.id}
                type="button"
                onClick={() => openArticle(art.id)}
                className={`flex w-full items-center gap-2 rounded-[7px] px-2 py-1.5 text-left text-[12px] transition-colors ${
                  active
                    ? "bg-[var(--bg-canvas)] font-semibold text-[var(--text-primary)] shadow-xs ring-1 ring-[var(--border-subtle)]"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
                }`}
              >
                <span
                  className="h-2 w-2 shrink-0 rounded-full"
                  style={{ backgroundColor: accent.dot }}
                />
                <span className="truncate">{art.title}</span>
              </button>
            );
          })}
        </div>
      </FolderSidebar>

      {/* Main Editor + Preview Area */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden bg-[var(--bg-canvas)]">
        {error ? (
          <div className="p-3">
            <ErrorBanner message={error} onRetry={() => setError(null)} retryLabel="Dismiss" />
          </div>
        ) : null}

        {loading && !activeArticle ? (
          <LoadingSkeleton rows={6} />
        ) : !activeArticle ? (
          <div className="flex flex-1 items-center justify-center p-8">
            <EmptyState
              title={locale === "vi" ? "Chưa có bài viết nào" : "No articles yet"}
              description={
                locale === "vi"
                  ? "Tạo bài viết đầu tiên để viết Markdown, nhúng ảnh, nối bài viết với [[ và tự động sinh Preview + Đồ thị liên kết."
                  : "Create your first Markdown article with live Preview, footnotes, and automatic Obsidian-style Knowledge Graph."
              }
              actionLabel={canWrite ? t(locale, "newArticle") : undefined}
              onAction={canWrite ? () => setCreateOpen(true) : undefined}
              icon={<FileText className="h-5 w-5" />}
            />
          </div>
        ) : (
          <>
            {/* Article Header */}
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] px-4 py-2.5">
              <div className="flex min-w-0 flex-1 items-center gap-2">
                <span
                  className="h-2.5 w-2.5 shrink-0 rounded-full"
                  style={{ backgroundColor: resolveAccentStyle(colorDraft, isDark).dot }}
                />
                <input
                  type="text"
                  disabled={!canWrite}
                  value={titleDraft}
                  onChange={(e) => {
                    setTitleDraft(e.target.value);
                    scheduleAutoSave(e.target.value, markdownDraft, colorDraft);
                  }}
                  className="min-w-[160px] flex-1 bg-transparent text-[16px] font-bold tracking-tight focus:outline-none"
                />
                <span className="hidden rounded bg-[var(--bg-muted)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--text-muted)] sm:inline">
                  v{activeArticle.version} ·{" "}
                  {saveState === "saving"
                    ? "Saving..."
                    : saveState === "dirty"
                      ? "Unsaved"
                      : "Saved"}
                </span>
                {activeArticle.last_editor?.type === "agent" ? (
                  <span className="hidden items-center gap-1 rounded bg-[var(--primary-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--primary-fg)] md:inline-flex">
                    <Bot className="h-3 w-3" />
                    {activeArticle.last_editor.name}
                  </span>
                ) : null}
              </div>

              <div className="flex items-center gap-1.5">
                {/* Split / Editor / Preview */}
                <div className="inline-flex rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-0.5 text-[11px]">
                  {(
                    [
                      { key: "split", label: t(locale, "splitMode"), icon: Columns2 },
                      { key: "editor", label: t(locale, "editorMode"), icon: FileText },
                      { key: "preview", label: t(locale, "previewMode"), icon: Eye },
                    ] as const
                  ).map((m) => {
                    const Icon = m.icon;
                    return (
                      <button
                        key={m.key}
                        type="button"
                        onClick={() => setViewMode(m.key)}
                        className={`inline-flex items-center gap-1 rounded-[5px] px-2 py-1 font-medium ${
                          viewMode === m.key
                            ? "bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                            : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                        }`}
                      >
                        <Icon className="h-3 w-3" />
                        <span className="hidden md:inline">{m.label}</span>
                      </button>
                    );
                  })}
                </div>

                {canWrite ? (
                  <button
                    type="button"
                    onClick={() =>
                      persistArticle(activeArticle.id, titleDraft, markdownDraft, colorDraft, true)
                    }
                    title="Save snapshot revision"
                    className="inline-flex items-center gap-1 rounded-[7px] border border-[var(--border-strong)] px-2.5 py-1 text-[11px] font-medium hover:bg-[var(--bg-muted)]"
                  >
                    <Save className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">{t(locale, "save")}</span>
                  </button>
                ) : null}

                <button
                  type="button"
                  onClick={openRevisionsModal}
                  title={t(locale, "history")}
                  className="rounded-[7px] border border-[var(--border-subtle)] p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
                >
                  <History className="h-3.5 w-3.5" />
                </button>

                {canWrite ? (
                  <button
                    type="button"
                    onClick={handleDeleteArticle}
                    title={t(locale, "delete")}
                    className="rounded-[7px] p-1.5 text-[var(--text-muted)] hover:bg-[var(--danger-bg)] hover:text-[var(--danger)]"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                ) : null}

                <button
                  type="button"
                  onClick={() => setRightOpen((o) => !o)}
                  title="Toggle Graph & Links Panel"
                  className="rounded-[7px] border border-[var(--border-subtle)] p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)]"
                >
                  {rightOpen ? (
                    <PanelRightClose className="h-3.5 w-3.5" />
                  ) : (
                    <PanelRightOpen className="h-3.5 w-3.5" />
                  )}
                </button>
              </div>
            </div>

            {/* Markdown Formatting Toolbar */}
            {viewMode !== "preview" && canWrite ? (
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-4 py-1.5 text-[11px]">
                <div className="flex flex-wrap items-center gap-1">
                  {[
                    { icon: Heading2, title: "Heading", text: "\n## " },
                    { icon: Bold, title: "Bold", text: "**bold**" },
                    { icon: Italic, title: "Italic", text: "*italic*" },
                    { icon: Code, title: "Code", text: "\n```\ncode\n```\n" },
                    { icon: List, title: "Bullet list", text: "\n- " },
                    { icon: CheckSquare, title: "Checklist", text: "\n- [ ] " },
                    { icon: Quote, title: "Quote", text: "\n> " },
                  ].map((btn) => {
                    const Icon = btn.icon;
                    return (
                      <button
                        key={btn.title}
                        type="button"
                        title={btn.title}
                        onClick={() => insertAtCursor(btn.text)}
                        className="rounded p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
                      >
                        <Icon className="h-3.5 w-3.5" />
                      </button>
                    );
                  })}

                  <span className="mx-1 h-4 w-px bg-[var(--border-subtle)]" />

                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    className="inline-flex items-center gap-1 rounded-[6px] px-2 py-1 font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
                  >
                    <ImagePlus className="h-3.5 w-3.5" />
                    Image
                  </button>
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept="image/*"
                    className="hidden"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) void handleImageUpload(f);
                      e.target.value = "";
                    }}
                  />

                  <button
                    type="button"
                    onClick={() => {
                      setLinkQuery("");
                      setLinkPickerOpen(true);
                    }}
                    className="inline-flex items-center gap-1 rounded-[6px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1 font-medium hover:border-[var(--border-strong)]"
                  >
                    <Link2 className="h-3.5 w-3.5" />
                    [[Link]]
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setRightOpen(true);
                      setRightTab("sources");
                    }}
                    className="inline-flex items-center gap-1 rounded-[6px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1 font-medium hover:border-[var(--border-strong)]"
                  >
                    <Database className="h-3.5 w-3.5" />
                    Cite [^]
                  </button>
                </div>

                <ColorPicker
                  value={colorDraft}
                  onChange={(c) => {
                    setColorDraft(c);
                    scheduleAutoSave(titleDraft, markdownDraft, c);
                  }}
                  compact
                />
              </div>
            ) : null}

            {/* Split Editor + Live Preview Body */}
            <div className="flex min-h-0 flex-1 overflow-hidden">
              {viewMode !== "preview" ? (
                <div
                  className={`flex min-w-0 flex-1 flex-col ${
                    viewMode === "split" ? "border-r border-[var(--border-subtle)]" : ""
                  }`}
                >
                  <textarea
                    ref={editorRef}
                    disabled={!canWrite}
                    value={markdownDraft}
                    onChange={(e) => {
                      const val = e.target.value;
                      setMarkdownDraft(val);
                      scheduleAutoSave(titleDraft, val, colorDraft);
                      const pos = e.target.selectionStart;
                      if (pos >= 2 && val.slice(pos - 2, pos) === "[[") {
                        setLinkQuery("");
                        setLinkPickerOpen(true);
                      }
                    }}
                    onPaste={(e) => {
                      const imgItem = Array.from(e.clipboardData.items).find((i) =>
                        i.type.startsWith("image/"),
                      );
                      if (imgItem) {
                        const f = imgItem.getAsFile();
                        if (f) {
                          e.preventDefault();
                          void handleImageUpload(f);
                        }
                      }
                    }}
                    placeholder={
                      locale === "vi"
                        ? "Viết Markdown... Gõ [[ để liên kết bài viết hoặc nguồn lưu trữ; dán ảnh trực tiếp..."
                        : "Write Markdown... Type [[ to link articles or Storage sources; paste images directly..."
                    }
                    className="h-full w-full resize-none bg-[var(--bg-canvas)] p-6 font-mono text-[13px] leading-relaxed text-[var(--text-primary)] focus:outline-none"
                  />
                </div>
              ) : null}

              {viewMode !== "editor" ? (
                <div className="min-w-0 flex-1 overflow-hidden bg-[var(--bg-canvas)]">
                  <MarkdownPreview
                    markdown={markdownDraft}
                    resolvedLinks={activeArticle.resolved_links}
                    footnotes={activeArticle.footnotes}
                    onNavigateArticle={(targetPid, aid) => {
                      if (targetPid && targetPid !== projectId) {
                        onJumpCrossProjectArticle(targetPid, aid);
                      } else {
                        void openArticle(aid);
                      }
                    }}
                    onNavigateSource={(_targetPid, sid) => onJumpToSource(sid)}
                  />
                </div>
              ) : null}
            </div>
          </>
        )}
      </div>

      {/* Component 3: Collapsible Right Panel (Graph | Links & Footnotes | Quick Sources) */}
      {rightOpen ? (
        <aside className="flex w-[340px] shrink-0 flex-col border-l border-[var(--border-subtle)] bg-[var(--bg-subtle)]">
          <div className="grid grid-cols-3 border-b border-[var(--border-subtle)] text-[11px] font-medium">
            {(
              [
                { key: "graph", label: t(locale, "graphTab"), icon: GitBranch },
                { key: "links", label: "Links", icon: Link2 },
                { key: "sources", label: t(locale, "sourcesTab"), icon: Database },
              ] as const
            ).map((tb) => {
              const Icon = tb.icon;
              return (
                <button
                  key={tb.key}
                  type="button"
                  onClick={() => setRightTab(tb.key)}
                  className={`inline-flex items-center justify-center gap-1 border-b-2 py-2.5 ${
                    rightTab === tb.key
                      ? "border-[var(--text-primary)] bg-[var(--bg-canvas)] text-[var(--text-primary)]"
                      : "border-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {tb.label}
                </button>
              );
            })}
          </div>

          <div className="flex-1 overflow-y-auto p-3.5">
            {rightTab === "graph" ? (
              <div className="space-y-3">
                <div className="flex items-center justify-between gap-2 text-[11px]">
                  <div className="inline-flex rounded-[6px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-0.5">
                    <button
                      type="button"
                      onClick={() => setGraphScope("local")}
                      className={`rounded px-2 py-0.5 font-medium ${
                        graphScope === "local"
                          ? "bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                          : "text-[var(--text-secondary)]"
                      }`}
                    >
                      {t(locale, "localGraph")}
                    </button>
                    <button
                      type="button"
                      onClick={() => setGraphScope("global")}
                      className={`rounded px-2 py-0.5 font-medium ${
                        graphScope === "global"
                          ? "bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                          : "text-[var(--text-secondary)]"
                      }`}
                    >
                      {t(locale, "globalGraph")}
                    </button>
                  </div>

                  {graphScope === "local" ? (
                    <select
                      value={graphDepth}
                      onChange={(e) => setGraphDepth(Number(e.target.value))}
                      className="rounded-[6px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-1.5 py-0.5 text-[11px]"
                    >
                      <option value={1}>1 hop</option>
                      <option value={2}>2 hops</option>
                      <option value={3}>3 hops</option>
                    </select>
                  ) : null}
                </div>

                <div className="flex flex-wrap gap-3 text-[11px] text-[var(--text-secondary)]">
                  <label className="inline-flex items-center gap-1.5">
                    <input
                      type="checkbox"
                      checked={includeSources}
                      onChange={(e) => setIncludeSources(e.target.checked)}
                    />
                    {t(locale, "showSources")}
                  </label>
                  <label className="inline-flex items-center gap-1.5">
                    <input
                      type="checkbox"
                      checked={includeCrossProject}
                      onChange={(e) => setIncludeCrossProject(e.target.checked)}
                    />
                    {t(locale, "showCrossProject")}
                  </label>
                </div>

                <KnowledgeGraph
                  graph={graphData}
                  activeNodeId={activeArticle?.id ?? null}
                  height={330}
                  compact
                  onNodeClick={handleGraphNodeClick}
                />

                <p className="text-[11px] text-[var(--text-muted)]">
                  {graphData.nodes.length} nodes · {graphData.edges.length} edges
                </p>
              </div>
            ) : rightTab === "links" ? (
              <div className="space-y-4 text-[12px]">
                <div>
                  <p className="mb-1.5 text-[10px] font-bold uppercase tracking-[0.06em] text-[var(--text-muted)]">
                    Outgoing Links ({activeArticle?.resolved_links.length ?? 0})
                  </p>
                  {!activeArticle || activeArticle.resolved_links.length === 0 ? (
                    <p className="text-[11px] text-[var(--text-muted)]">No outgoing links.</p>
                  ) : (
                    <div className="space-y-1.5">
                      {activeArticle.resolved_links.map((lnk, idx) => (
                        <div
                          key={`${lnk.raw_target_id}-${idx}`}
                          className="flex items-center justify-between gap-2 rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2.5 py-1.5"
                        >
                          <span className="truncate font-medium">
                            {lnk.resolved_title || lnk.display_label}
                          </span>
                          {lnk.status === "broken" ? (
                            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-[var(--danger)]" />
                          ) : lnk.status === "restricted" ? (
                            <Lock className="h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />
                          ) : (
                            <span className="font-mono text-[9px] uppercase text-[var(--text-muted)]">
                              {lnk.target_type}
                            </span>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div>
                  <p className="mb-1.5 text-[10px] font-bold uppercase tracking-[0.06em] text-[var(--text-muted)]">
                    Backlinks ({activeArticle?.backlinks.length ?? 0})
                  </p>
                  {!activeArticle || activeArticle.backlinks.length === 0 ? (
                    <p className="text-[11px] text-[var(--text-muted)]">No incoming backlinks.</p>
                  ) : (
                    <div className="space-y-1.5">
                      {activeArticle.backlinks.map((bl) => (
                        <button
                          key={bl.source_article_id}
                          type="button"
                          onClick={() => {
                            if (bl.is_cross_project) {
                              onJumpCrossProjectArticle(bl.source_project_id, bl.source_article_id);
                            } else {
                              void openArticle(bl.source_article_id);
                            }
                          }}
                          className="flex w-full items-center justify-between gap-2 rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2.5 py-1.5 text-left hover:border-[var(--border-strong)]"
                        >
                          <span className="truncate font-medium">{bl.title}</span>
                          {bl.is_cross_project ? (
                            <span className="font-mono text-[9px] text-[var(--text-muted)]">
                              CROSS
                            </span>
                          ) : null}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ) : (
              /* Quick Storage Sources Picker */
              <div className="space-y-3">
                <div className="flex items-center gap-1.5 rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2.5 py-1.5">
                  <Search className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                  <input
                    type="text"
                    value={quickSourceQ}
                    onChange={(e) => setQuickSourceQ(e.target.value)}
                    placeholder={
                      locale === "vi" ? "Tìm nguồn để chèn footnote..." : "Find source to cite..."
                    }
                    className="w-full bg-transparent text-[12px] focus:outline-none"
                  />
                </div>

                <div className="space-y-2">
                  {quickSources.length === 0 ? (
                    <p className="py-4 text-center text-[11px] text-[var(--text-muted)]">
                      No Storage sources found.
                    </p>
                  ) : (
                    quickSources.map((src) => (
                      <div
                        key={src.id}
                        className="rounded-[8px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-2.5 text-[12px]"
                      >
                        <p className="line-clamp-2 font-medium">{src.title}</p>
                        <p className="mt-0.5 text-[10px] text-[var(--text-muted)]">
                          {src.source_type.toUpperCase()} ·{" "}
                          {formatDateTime(src.source_published_at || src.uploaded_at, locale, true)}
                        </p>
                        <div className="mt-2 flex items-center gap-1.5">
                          {canWrite && activeArticle ? (
                            <button
                              type="button"
                              onClick={() => handleInsertSourceCitation(src)}
                              className="inline-flex items-center gap-1 rounded-[6px] bg-[var(--primary-bg)] px-2 py-1 text-[11px] font-medium text-[var(--primary-fg)] hover:opacity-90"
                            >
                              <Sparkles className="h-3 w-3" />
                              Insert Citation [^]
                            </button>
                          ) : null}
                          <button
                            type="button"
                            onClick={() => onJumpToSource(src.id)}
                            className="rounded-[6px] border border-[var(--border-subtle)] px-2 py-1 text-[11px] hover:bg-[var(--bg-muted)]"
                          >
                            View
                          </button>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>
        </aside>
      ) : null}

      {/* New Article Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title={t(locale, "newArticle")}
        maxWidthClass="max-w-md"
      >
        <form onSubmit={handleCreateArticle} className="space-y-4">
          <div>
            <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
              {locale === "vi" ? "Tiêu đề bài viết" : "Article title"}
            </label>
            <input
              type="text"
              required
              autoFocus
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="System Architecture Synthesis"
              className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px]"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-[12px] font-medium text-[var(--text-secondary)]">
              {locale === "vi" ? "Màu nhận diện" : "Accent color"}
            </label>
            <ColorPicker value={newColor} onChange={setNewColor} />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setCreateOpen(false)}
              className="rounded-[8px] border border-[var(--border-strong)] px-3 py-1.5 text-[12px]"
            >
              {t(locale, "cancel")}
            </button>
            <button
              type="submit"
              className="rounded-[8px] bg-[var(--primary-bg)] px-4 py-1.5 text-[12px] font-semibold text-[var(--primary-fg)]"
            >
              {t(locale, "create")}
            </button>
          </div>
        </form>
      </Modal>

      {/* `[[` Wiki-Link Cross-Project Picker Modal */}
      <Modal
        open={linkPickerOpen}
        onClose={() => setLinkPickerOpen(false)}
        title={
          locale === "vi"
            ? "Chèn liên kết [[Article / Storage Source]]"
            : "Insert [[Article / Storage Source]] Link"
        }
        maxWidthClass="max-w-lg"
      >
        <div className="space-y-3">
          <div className="flex gap-1.5 text-[12px]">
            {(
              [
                { key: "current_project", label: "This Project" },
                { key: "my_projects", label: "My Projects" },
                { key: "shared", label: "Shared" },
              ] as const
            ).map((sc) => (
              <button
                key={sc.key}
                type="button"
                onClick={() => setLinkScope(sc.key)}
                className={`rounded-[7px] px-2.5 py-1 font-medium ${
                  linkScope === sc.key
                    ? "bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                    : "border border-[var(--border-subtle)] text-[var(--text-secondary)]"
                }`}
              >
                {sc.label}
              </button>
            ))}
          </div>

          <input
            type="text"
            autoFocus
            value={linkQuery}
            onChange={(e) => setLinkQuery(e.target.value)}
            placeholder={
              locale === "vi" ? "Tìm bài viết hoặc nguồn lưu trữ..." : "Search articles or sources..."
            }
            className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px]"
          />

          <div className="max-h-64 space-y-1 overflow-y-auto">
            {linkHits.length === 0 ? (
              <p className="py-6 text-center text-[12px] text-[var(--text-muted)]">
                No matching articles or sources.
              </p>
            ) : (
              linkHits.map((hit) => (
                <button
                  key={`${hit.entity_type}-${hit.id}`}
                  type="button"
                  onClick={() => {
                    const syntax = `[[${hit.entity_type}:${hit.id}|${hit.title}]]`;
                    insertAtCursor(syntax, true);
                    setLinkPickerOpen(false);
                  }}
                  className="flex w-full items-center justify-between gap-2 rounded-[8px] border border-[var(--border-subtle)] px-3 py-2 text-left text-[12px] hover:bg-[var(--bg-subtle)]"
                >
                  <div className="min-w-0">
                    <p className="truncate font-medium">{hit.title}</p>
                    <p className="truncate text-[11px] text-[var(--text-muted)]">
                      {hit.project_name}
                    </p>
                  </div>
                  <span className="shrink-0 rounded bg-[var(--bg-muted)] px-1.5 py-0.5 font-mono text-[10px] uppercase">
                    {hit.entity_type}
                  </span>
                </button>
              ))
            )}
          </div>
        </div>
      </Modal>

      {/* Revisions History Modal */}
      <Modal
        open={revisionsOpen}
        onClose={() => setRevisionsOpen(false)}
        title={locale === "vi" ? "Lịch sử phiên bản (Revisions)" : "Article Revision History"}
        subtitle={activeArticle?.title}
        maxWidthClass="max-w-lg"
      >
        <div className="space-y-2">
          {revisions.length === 0 ? (
            <p className="py-4 text-center text-[12px] text-[var(--text-muted)]">
              No revisions found.
            </p>
          ) : (
            revisions.map((rev) => (
              <div
                key={rev.id}
                className="flex items-center justify-between gap-3 rounded-[9px] border border-[var(--border-subtle)] px-3.5 py-2.5 text-[12px]"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-semibold">v{rev.version}</span>
                    <span className="font-medium">{rev.actor.name}</span>
                    {rev.actor.type === "agent" ? (
                      <span className="rounded bg-[var(--primary-bg)] px-1.5 py-0.5 font-mono text-[9px] text-[var(--primary-fg)]">
                        AI AGENT
                      </span>
                    ) : null}
                  </div>
                  <p className="mt-0.5 truncate text-[11px] text-[var(--text-secondary)]">
                    {rev.change_summary || rev.title} · {formatDateTime(rev.created_at, locale)}
                  </p>
                </div>
                {canWrite && activeArticle && rev.version !== activeArticle.version ? (
                  <button
                    type="button"
                    onClick={async () => {
                      const restored = await articlesApi.restoreRevision(
                        projectId,
                        activeArticle.id,
                        rev.version,
                      );
                      setActiveArticle(restored);
                      setTitleDraft(restored.title);
                      setMarkdownDraft(restored.content_markdown);
                      setRevisionsOpen(false);
                      await loadList();
                      await loadGraph(restored.id);
                    }}
                    className="inline-flex shrink-0 items-center gap-1 rounded-[7px] border border-[var(--border-strong)] px-2.5 py-1 text-[11px] font-medium hover:bg-[var(--bg-muted)]"
                  >
                    <RotateCcw className="h-3 w-3" />
                    Restore
                  </button>
                ) : null}
              </div>
            ))
          )}
        </div>
      </Modal>
    </div>
  );
}
