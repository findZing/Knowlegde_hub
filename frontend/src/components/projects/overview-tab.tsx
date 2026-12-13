/**
 * Project Tab 1 — Overview (`Tổng quan`):
 * KPI Stat Cards, Interactive Mini Knowledge Graph, Pinned & Recent Items,
 * Members & AI Agent Bots, and Activity Feed with Agent attribution badges.
 */

"use client";

import React, { useState } from "react";
import {
  Activity,
  Bot,
  Database,
  FileText,
  GitBranch,
  LayoutGrid,
  Pin,
  Plus,
  Share2,
} from "lucide-react";
import { useApp } from "@/context/app-context";
import { resolveAccentStyle } from "@/lib/colors";
import { formatDateTime } from "@/lib/format";
import { t } from "@/lib/i18n";
import { KnowledgeGraph } from "@/components/graph/knowledge-graph";
import { ErrorBanner, LoadingSkeleton } from "@/components/ui/states";
import { projectsApi } from "@/services/api";
import type { GraphNodeDTO, OverviewItemSummary, ProjectOverview } from "@/types/api";

interface OverviewTabProps {
  overview: ProjectOverview | null;
  loading: boolean;
  error: string | null;
  canWrite: boolean;
  onRetry: () => void;
  onOpenShare: () => void;
  onQuickNavigate: (
    tab: "storage" | "articles" | "boards",
    opts?: { openNew?: boolean; itemId?: string },
  ) => void;
  onProjectUpdated: () => Promise<void> | void;
}

/**
 * Project Overview dashboard displaying metrics, mini graph, members/bots, and activity log.
 */
export function OverviewTab({
  overview,
  loading,
  error,
  canWrite,
  onRetry,
  onOpenShare,
  onQuickNavigate,
  onProjectUpdated,
}: OverviewTabProps) {
  const { isDark, locale } = useApp();
  const [editingDesc, setEditingDesc] = useState(false);
  const [descDraft, setDescDraft] = useState("");
  const [savingDesc, setSavingDesc] = useState(false);

  if (loading && !overview) return <LoadingSkeleton rows={5} />;
  if (error) {
    return (
      <div className="p-6">
        <ErrorBanner message={error} onRetry={onRetry} />
      </div>
    );
  }
  if (!overview) return null;

  const { project, counts, members, pinned_items, recent_items, recent_activities, mini_graph } =
    overview;

  const handleSaveDesc = async () => {
    setSavingDesc(true);
    try {
      await projectsApi.update(project.id, { description: descDraft.trim() });
      setEditingDesc(false);
      await onProjectUpdated();
    } finally {
      setSavingDesc(false);
    }
  };

  const openOverviewItem = (item: OverviewItemSummary) => {
    if (item.entity_type === "source") {
      onQuickNavigate("storage", { itemId: item.id });
    } else if (item.entity_type === "article") {
      onQuickNavigate("articles", { itemId: item.id });
    } else {
      onQuickNavigate("boards", { itemId: item.id });
    }
  };

  const handleGraphClick = (node: GraphNodeDTO) => {
    if (node.node_type === "article" && node.status === "valid") {
      onQuickNavigate("articles", { itemId: node.id });
    } else if (node.node_type === "source" && node.status === "valid") {
      onQuickNavigate("storage", { itemId: node.id });
    }
  };

  return (
    <div className="h-full overflow-y-auto px-7 py-6">
      <div className="mx-auto max-w-6xl space-y-6">
        {/* Project Header + Quick Actions */}
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[var(--border-subtle)] pb-5">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2.5">
              <span
                className="h-3 w-3 rounded-full"
                style={{ backgroundColor: resolveAccentStyle(project.color, isDark).dot }}
              />
              <h1 className="text-[24px] font-bold tracking-[-0.02em]">{project.name}</h1>
              <span className="rounded border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-2 py-0.5 font-mono text-[10px] uppercase text-[var(--text-secondary)]">
                {project.role}
              </span>
            </div>

            {editingDesc ? (
              <div className="mt-2 flex max-w-xl items-center gap-2">
                <input
                  type="text"
                  autoFocus
                  value={descDraft}
                  onChange={(e) => setDescDraft(e.target.value)}
                  className="flex-1 rounded-[7px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-2.5 py-1 text-[13px]"
                />
                <button
                  type="button"
                  disabled={savingDesc}
                  onClick={handleSaveDesc}
                  className="rounded-[7px] bg-[var(--primary-bg)] px-3 py-1 text-[12px] font-medium text-[var(--primary-fg)]"
                >
                  {t(locale, "save")}
                </button>
                <button
                  type="button"
                  onClick={() => setEditingDesc(false)}
                  className="rounded-[7px] border border-[var(--border-subtle)] px-2.5 py-1 text-[12px]"
                >
                  {t(locale, "cancel")}
                </button>
              </div>
            ) : (
              <p
                onClick={() => {
                  if (!canWrite) return;
                  setDescDraft(project.description || "");
                  setEditingDesc(true);
                }}
                className={`mt-1.5 max-w-2xl text-[13px] text-[var(--text-secondary)] ${
                  canWrite ? "cursor-pointer hover:text-[var(--text-primary)]" : ""
                }`}
              >
                {project.description ||
                  (canWrite
                    ? locale === "vi"
                      ? "Nhấn để thêm mô tả ngắn cho Project..."
                      : "Click to add a project description..."
                    : "—")}
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={onOpenShare}
              className="inline-flex items-center gap-1.5 rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-1.5 text-[12px] font-medium hover:bg-[var(--bg-muted)]"
            >
              <Share2 className="h-3.5 w-3.5" />
              {t(locale, "share")}
            </button>
            {canWrite ? (
              <>
                <button
                  type="button"
                  onClick={() => onQuickNavigate("storage", { openNew: true })}
                  className="inline-flex items-center gap-1 rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-1.5 text-[12px] font-medium hover:bg-[var(--bg-muted)]"
                >
                  <Plus className="h-3.5 w-3.5" />
                  {t(locale, "addSource")}
                </button>
                <button
                  type="button"
                  onClick={() => onQuickNavigate("articles", { openNew: true })}
                  className="inline-flex items-center gap-1 rounded-[8px] bg-[var(--primary-bg)] px-3 py-1.5 text-[12px] font-semibold text-[var(--primary-fg)] hover:opacity-90"
                >
                  <Plus className="h-3.5 w-3.5" />
                  {t(locale, "newArticle")}
                </button>
              </>
            ) : null}
          </div>
        </div>

        {/* 4 KPI Stat Cards */}
        <div className="grid grid-cols-2 gap-3.5 lg:grid-cols-4">
          {[
            {
              label: locale === "vi" ? "Nguồn lưu trữ" : "Storage Sources",
              value: counts.sources_count,
              icon: Database,
              tab: "storage" as const,
            },
            {
              label: locale === "vi" ? "Bài viết" : "Articles",
              value: counts.articles_count,
              icon: FileText,
              tab: "articles" as const,
            },
            {
              label: locale === "vi" ? "Board trực quan" : "Visual Boards",
              value: counts.boards_count,
              icon: LayoutGrid,
              tab: "boards" as const,
            },
            {
              label: locale === "vi" ? "Liên kết tri thức" : "Knowledge Links",
              value: counts.links_count,
              icon: GitBranch,
              tab: "articles" as const,
            },
          ].map((kpi) => {
            const Icon = kpi.icon;
            return (
              <button
                key={kpi.label}
                type="button"
                onClick={() => onQuickNavigate(kpi.tab)}
                className="flex flex-col rounded-[10px] border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-4 text-left transition-colors hover:border-[var(--border-strong)]"
              >
                <div className="flex w-full items-center justify-between text-[var(--text-muted)]">
                  <span className="text-[11px] font-bold uppercase tracking-[0.06em]">
                    {kpi.label}
                  </span>
                  <Icon className="h-4 w-4" />
                </div>
                <span className="mt-2 font-mono text-[26px] font-bold tracking-tight text-[var(--text-primary)]">
                  {kpi.value}
                </span>
              </button>
            );
          })}
        </div>

        {/* 2-Column Main Grid */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Left Column (7 cols): Mini Knowledge Graph + Pinned & Recent */}
          <div className="space-y-6 lg:col-span-7">
            <section className="space-y-2.5">
              <div className="flex items-center justify-between">
                <h2 className="text-[14px] font-semibold">
                  {locale === "vi" ? "Đồ thị Tri thức Project" : "Project Knowledge Graph"}
                </h2>
                <button
                  type="button"
                  onClick={() => onQuickNavigate("articles")}
                  className="text-[12px] font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                >
                  {locale === "vi" ? "Mở trong Bài viết →" : "Open in Articles →"}
                </button>
              </div>
              <KnowledgeGraph graph={mini_graph} height={300} onNodeClick={handleGraphClick} />
            </section>

            <section className="rounded-[12px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-4">
              <h2 className="mb-3 flex items-center gap-1.5 text-[13px] font-semibold">
                <Pin className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                {t(locale, "pinnedRecent")}
              </h2>
              {pinned_items.length === 0 && recent_items.length === 0 ? (
                <p className="py-4 text-[12px] text-[var(--text-muted)]">
                  {locale === "vi"
                    ? "Chưa có mục nào được ghim hoặc cập nhật gần đây."
                    : "No pinned or recent items yet."}
                </p>
              ) : (
                <div className="divide-y divide-[var(--border-subtle)]">
                  {[...pinned_items, ...recent_items].slice(0, 8).map((item) => {
                    const accent = resolveAccentStyle(item.color, isDark);
                    return (
                      <button
                        key={`${item.entity_type}-${item.id}`}
                        type="button"
                        onClick={() => openOverviewItem(item)}
                        className="flex w-full items-center justify-between gap-3 py-2 text-left hover:bg-[var(--bg-subtle)]"
                      >
                        <div className="flex min-w-0 items-center gap-2.5">
                          <span
                            className="h-2 w-2 shrink-0 rounded-full"
                            style={{ backgroundColor: accent.dot }}
                          />
                          <div className="min-w-0">
                            <p className="truncate text-[13px] font-medium">{item.title}</p>
                            {item.subtitle ? (
                              <p className="truncate text-[11px] text-[var(--text-muted)]">
                                {item.subtitle}
                              </p>
                            ) : null}
                          </div>
                        </div>
                        <span className="shrink-0 rounded border border-[var(--border-subtle)] px-1.5 py-0.5 font-mono text-[10px] uppercase text-[var(--text-muted)]">
                          {item.entity_type}
                        </span>
                      </button>
                    );
                  })}
                </div>
              )}
            </section>
          </div>

          {/* Right Column (5 cols): Members & Bots + Recent Activity */}
          <div className="space-y-6 lg:col-span-5">
            <section className="rounded-[12px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-4">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-[13px] font-semibold">
                  {t(locale, "members")} ({members.length})
                </h2>
                <button
                  type="button"
                  onClick={onOpenShare}
                  className="text-[12px] font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                >
                  {locale === "vi" ? "Quản lý" : "Manage"}
                </button>
              </div>
              <div className="space-y-2">
                {members.map((m) => (
                  <div key={m.id} className="flex items-center justify-between gap-2 text-[12px]">
                    <div className="flex min-w-0 items-center gap-2">
                      <span
                        className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[10px] font-semibold ${
                          m.member_type === "agent"
                            ? "bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                            : "bg-[var(--bg-muted)] text-[var(--text-primary)]"
                        }`}
                      >
                        {m.member_type === "agent" ? (
                          <Bot className="h-3 w-3" />
                        ) : (
                          m.display_name.slice(0, 1).toUpperCase()
                        )}
                      </span>
                      <span className="truncate font-medium">{m.display_name}</span>
                      {m.member_type === "agent" ? (
                        <span className="rounded bg-[var(--primary-bg)] px-1.5 py-0.5 font-mono text-[9px] text-[var(--primary-fg)]">
                          MCP
                        </span>
                      ) : null}
                    </div>
                    <span className="font-mono text-[10px] uppercase text-[var(--text-muted)]">
                      {m.role}
                    </span>
                  </div>
                ))}
              </div>
            </section>

            <section className="rounded-[12px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-4">
              <h2 className="mb-3 flex items-center gap-1.5 text-[13px] font-semibold">
                <Activity className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                {locale === "vi" ? "Hoạt động gần đây" : "Recent Activity"}
              </h2>
              {recent_activities.length === 0 ? (
                <p className="py-4 text-[12px] text-[var(--text-muted)]">
                  {locale === "vi" ? "Chưa có hoạt động nào." : "No recent activity."}
                </p>
              ) : (
                <div className="space-y-3">
                  {recent_activities.slice(0, 12).map((act) => (
                    <div
                      key={act.id}
                      className="flex items-start justify-between gap-2 border-b border-[var(--border-subtle)] pb-2.5 last:border-none last:pb-0"
                    >
                      <div className="min-w-0 text-[12px]">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-medium text-[var(--text-primary)]">
                            {act.actor.name}
                          </span>
                          {act.actor.type === "agent" ? (
                            <span className="inline-flex items-center gap-0.5 rounded bg-[var(--primary-bg)] px-1.5 py-0.5 font-mono text-[9px] font-semibold text-[var(--primary-fg)]">
                              <Bot className="h-2.5 w-2.5" />
                              AI Agent · MCP
                            </span>
                          ) : null}
                          <span className="text-[var(--text-secondary)]">{act.action}</span>
                        </div>
                        {act.entity_title ? (
                          <p className="mt-0.5 truncate text-[11px] text-[var(--text-secondary)]">
                            {act.entity_title}
                          </p>
                        ) : null}
                      </div>
                      <span className="shrink-0 text-[10px] text-[var(--text-muted)]">
                        {formatDateTime(act.created_at, locale, true)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        </div>
      </div>
    </div>
  );
}
