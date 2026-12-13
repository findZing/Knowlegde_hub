/**
 * Project Workspace Page (`/projects/[id]`):
 * Two-tier navigation architecture:
 * - Level-1 Left Navigation Sidebar (`200px`, collapsible to `56px` icon rail) with
 *   4 primary tabs: Overview (`Tổng quan`), Storage (`Lưu trữ`), Articles (`Bài viết`), Visual Board (`Board`)
 * - Right Workspace mounting the active tab (with Level-2 Folder Sidebar inside Storage, Articles, and Boards)
 * - Live SSE subscription updating tabs immediately when AI Agents or collaborators write via MCP/REST.
 */

"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import {
  Bot,
  ChevronLeft,
  ChevronRight,
  Database,
  FileText,
  LayoutDashboard,
  LayoutGrid,
  Share2,
} from "lucide-react";
import { useApp } from "@/context/app-context";
import { useProjectSse } from "@/hooks/use-project-sse";
import { resolveAccentStyle } from "@/lib/colors";
import { t } from "@/lib/i18n";
import { AuthGuard } from "@/components/shell/auth-guard";
import { OverviewTab } from "@/components/projects/overview-tab";
import { ShareMembersModal } from "@/components/projects/share-members-modal";
import { StorageTab } from "@/components/storage/storage-tab";
import { ArticlesTab } from "@/components/articles/articles-tab";
import { BoardsTab } from "@/components/boards/boards-tab";
import { ErrorBanner, LoadingSkeleton } from "@/components/ui/states";
import { projectsApi } from "@/services/api";
import type { Project, ProjectOverview } from "@/types/api";

type ProjectTabKey = "overview" | "storage" | "articles" | "boards";

function ProjectWorkspaceInner() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const searchParams = useSearchParams();
  const projectId = params.id;

  const { isDark, locale, openProjectTab, setSseStatus } = useApp();

  const initialTab = (searchParams.get("tab") as ProjectTabKey) || "overview";
  const [activeTab, setActiveTab] = useState<ProjectTabKey>(
    ["overview", "storage", "articles", "boards"].includes(initialTab) ? initialTab : "overview",
  );
  const [railCollapsed, setRailCollapsed] = useState(false);

  const [project, setProject] = useState<Project | null>(null);
  const [overview, setOverview] = useState<ProjectOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [shareOpen, setShareOpen] = useState(false);
  const [targetSourceId, setTargetSourceId] = useState<string | null>(searchParams.get("source"));
  const [targetArticleId, setTargetArticleId] = useState<string | null>(
    searchParams.get("article"),
  );
  const [targetBoardId, setTargetBoardId] = useState<string | null>(searchParams.get("board"));
  const [autoOpenNew, setAutoOpenNew] = useState<"storage" | "articles" | null>(null);

  // Version counter bumped on SSE events so active sub-views re-fetch cleanly
  const [sseVersion, setSseVersion] = useState(0);

  const loadProjectAndOverview = useCallback(async () => {
    setError(null);
    try {
      const [proj, ov] = await Promise.all([
        projectsApi.get(projectId),
        projectsApi.overview(projectId),
      ]);
      setProject(proj);
      setOverview(ov);
      openProjectTab(proj);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load project.");
    } finally {
      setLoading(false);
    }
  }, [projectId, openProjectTab]);

  useEffect(() => {
    setLoading(true);
    void loadProjectAndOverview();
  }, [loadProjectAndOverview]);

  // Sync URL query params when navigating via Command Palette
  useEffect(() => {
    const qTab = searchParams.get("tab") as ProjectTabKey | null;
    if (qTab && ["overview", "storage", "articles", "boards"].includes(qTab)) {
      setActiveTab(qTab);
    }
    if (searchParams.get("source")) setTargetSourceId(searchParams.get("source"));
    if (searchParams.get("article")) setTargetArticleId(searchParams.get("article"));
    if (searchParams.get("board")) setTargetBoardId(searchParams.get("board"));
  }, [searchParams]);

  // Realtime SSE stream for this project
  useProjectSse(
    projectId,
    (ev) => {
      if (ev.event === "connected") return;
      setSseVersion((v) => v + 1);
      void loadProjectAndOverview();
    },
    setSseStatus,
  );

  const canWrite = project?.role === "owner" || project?.role === "editor";
  const accent = resolveAccentStyle(project?.color, isDark);
  const hasActiveBot = Boolean(overview?.members.some((m) => m.member_type === "agent"));

  if (loading && !project) {
    return (
      <div className="p-8">
        <LoadingSkeleton rows={6} />
      </div>
    );
  }

  if (error && !project) {
    return (
      <div className="mx-auto max-w-2xl p-8">
        <ErrorBanner message={error} onRetry={loadProjectAndOverview} />
      </div>
    );
  }

  return (
    <div className="flex h-full overflow-hidden bg-[var(--bg-canvas)]">
      {/* Level-1 Left Navigation Sidebar (200px or 56px icon rail) */}
      <aside
        className={`flex shrink-0 flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-subtle)] transition-all ${
          railCollapsed ? "w-[56px] items-center px-1.5 py-3" : "w-[206px] p-3"
        }`}
      >
        {/* Project Title & Collapse Button */}
        <div
          className={`mb-4 flex items-center ${
            railCollapsed ? "justify-center" : "justify-between gap-2"
          }`}
        >
          {!railCollapsed ? (
            <div className="flex min-w-0 items-center gap-2">
              <span
                className="h-2.5 w-2.5 shrink-0 rounded-full"
                style={{ backgroundColor: accent.dot }}
              />
              <span className="truncate text-[13px] font-bold tracking-tight">
                {project?.name}
              </span>
            </div>
          ) : null}
          <button
            type="button"
            onClick={() => setRailCollapsed((c) => !c)}
            title={railCollapsed ? "Expand navigation" : "Collapse navigation"}
            className="rounded-[6px] p-1 text-[var(--text-muted)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
          >
            {railCollapsed ? (
              <ChevronRight className="h-4 w-4" />
            ) : (
              <ChevronLeft className="h-4 w-4" />
            )}
          </button>
        </div>

        {/* 4 Primary Project Tabs */}
        <nav className="w-full space-y-1 text-[13px]">
          {(
            [
              { key: "overview", label: t(locale, "overview"), icon: LayoutDashboard },
              {
                key: "storage",
                label: t(locale, "storage"),
                icon: Database,
                count: overview?.counts.sources_count,
              },
              {
                key: "articles",
                label: t(locale, "articles"),
                icon: FileText,
                count: overview?.counts.articles_count,
              },
              {
                key: "boards",
                label: t(locale, "boards"),
                icon: LayoutGrid,
                count: overview?.counts.boards_count,
              },
            ] as const
          ).map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.key;
            return (
              <button
                key={item.key}
                type="button"
                title={item.label}
                onClick={() => {
                  setActiveTab(item.key);
                  setAutoOpenNew(null);
                }}
                className={`flex w-full items-center rounded-[8px] py-2 font-medium transition-colors ${
                  railCollapsed ? "justify-center px-0" : "justify-between px-2.5"
                } ${
                  active
                    ? "bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
                }`}
              >
                <span className="inline-flex items-center gap-2">
                  <Icon className="h-4 w-4 shrink-0" />
                  {!railCollapsed ? <span>{item.label}</span> : null}
                </span>
                {!railCollapsed && "count" in item && item.count !== undefined ? (
                  <span
                    className={`font-mono text-[10px] ${
                      active ? "opacity-80" : "text-[var(--text-muted)]"
                    }`}
                  >
                    {item.count}
                  </span>
                ) : null}
              </button>
            );
          })}
        </nav>

        {/* Share & Quick Summary Footer */}
        <div className="mt-auto w-full space-y-2 border-t border-[var(--border-subtle)] pt-3">
          <button
            type="button"
            onClick={() => setShareOpen(true)}
            title={t(locale, "share")}
            className={`flex w-full items-center gap-2 rounded-[8px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] py-1.5 text-[12px] font-medium text-[var(--text-primary)] hover:border-[var(--border-strong)] ${
              railCollapsed ? "justify-center px-0" : "px-2.5"
            }`}
          >
            <Share2 className="h-3.5 w-3.5 shrink-0" />
            {!railCollapsed ? <span>{t(locale, "members")}</span> : null}
          </button>

          {!railCollapsed ? (
            <div className="rounded-[8px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2.5 py-2 text-[11px]">
              <div className="flex items-center justify-between text-[var(--text-secondary)]">
                <span className="inline-flex items-center gap-1">
                  <Bot className="h-3 w-3" />
                  AI Agent
                </span>
                <span
                  className={`font-mono text-[10px] ${
                    hasActiveBot ? "text-emerald-600 dark:text-emerald-400" : "text-[var(--text-muted)]"
                  }`}
                >
                  {hasActiveBot ? "Active" : "None"}
                </span>
              </div>
            </div>
          ) : null}
        </div>
      </aside>

      {/* Right Content Panel */}
      <div className="min-w-0 flex-1 overflow-hidden">
        {activeTab === "overview" ? (
          <OverviewTab
            overview={overview}
            loading={loading}
            error={error}
            canWrite={canWrite}
            onRetry={loadProjectAndOverview}
            onOpenShare={() => setShareOpen(true)}
            onProjectUpdated={loadProjectAndOverview}
            onQuickNavigate={(tab, opts) => {
              setActiveTab(tab);
              if (opts?.openNew && (tab === "storage" || tab === "articles")) {
                setAutoOpenNew(tab);
              }
              if (opts?.itemId) {
                if (tab === "storage") setTargetSourceId(opts.itemId);
                if (tab === "articles") setTargetArticleId(opts.itemId);
                if (tab === "boards") setTargetBoardId(opts.itemId);
              }
            }}
          />
        ) : activeTab === "storage" ? (
          <StorageTab
            projectId={projectId}
            canWrite={canWrite}
            initialOpenAdd={autoOpenNew === "storage"}
            initialSourceId={targetSourceId}
            sseVersion={sseVersion}
            onJumpToArticle={(aid) => {
              setTargetArticleId(aid);
              setActiveTab("articles");
            }}
          />
        ) : activeTab === "articles" ? (
          <ArticlesTab
            projectId={projectId}
            canWrite={canWrite}
            initialOpenNew={autoOpenNew === "articles"}
            initialArticleId={targetArticleId}
            sseVersion={sseVersion}
            onJumpToSource={(sid) => {
              setTargetSourceId(sid);
              setActiveTab("storage");
            }}
            onJumpCrossProjectArticle={(otherPid, aid) => {
              router.push(`/projects/${otherPid}?tab=articles&article=${aid}`);
            }}
          />
        ) : (
          <BoardsTab
            projectId={projectId}
            canWrite={canWrite}
            initialBoardId={targetBoardId}
            sseVersion={sseVersion}
            onJumpToArticle={(aid) => {
              setTargetArticleId(aid);
              setActiveTab("articles");
            }}
            onJumpToSource={(sid) => {
              setTargetSourceId(sid);
              setActiveTab("storage");
            }}
          />
        )}
      </div>

      <ShareMembersModal
        project={project}
        open={shareOpen}
        onClose={() => setShareOpen(false)}
        onUpdated={loadProjectAndOverview}
      />
    </div>
  );
}

/**
 * Authenticated Project Workspace page.
 */
export default function ProjectWorkspacePage() {
  return (
    <AuthGuard>
      <Suspense fallback={<LoadingSkeleton rows={6} />}>
        <ProjectWorkspaceInner />
      </Suspense>
    </AuthGuard>
  );
}
