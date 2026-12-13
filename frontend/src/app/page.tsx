/**
 * Home Screen (`/`): Planx-inspired Monochrome Left Sidebar + Pinned/Recent Cards +
 * Projects List with Create/Edit/Share/Star/Archive/Delete.
 */

"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Archive,
  Database,
  FileText,
  FolderKanban,
  KeyRound,
  Layers,
  LayoutGrid,
  MoreHorizontal,
  Pencil,
  Plus,
  Search,
  Settings,
  Share2,
  Star,
  Trash2,
  Users,
} from "lucide-react";
import { useApp } from "@/context/app-context";
import { resolveAccentStyle } from "@/lib/colors";
import { formatDateTime } from "@/lib/format";
import { t } from "@/lib/i18n";
import { AuthGuard } from "@/components/shell/auth-guard";
import { ColorPicker } from "@/components/ui/color-picker";
import { Modal } from "@/components/ui/modal";
import { EmptyState, ErrorBanner, LoadingSkeleton } from "@/components/ui/states";
import { ShareMembersModal } from "@/components/projects/share-members-modal";
import { projectsApi } from "@/services/api";
import type { Project } from "@/types/api";

type ProjectFilter = "all" | "shared" | "starred" | "archived";
type ProjectSort = "last_opened" | "updated" | "name";

function HomeWorkspaceContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { isDark, locale, openProjectTab } = useApp();

  const [projects, setProjects] = useState<Project[]>([]);
  const [filter, setFilter] = useState<ProjectFilter>("all");
  const [sort, setSort] = useState<ProjectSort>("last_opened");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Project create / edit modal
  const [modalOpen, setModalOpen] = useState(false);
  const [editingProject, setEditingProject] = useState<Project | null>(null);
  const [nameInput, setNameInput] = useState("");
  const [descInput, setDescInput] = useState("");
  const [colorInput, setColorInput] = useState("blue");
  const [saving, setSaving] = useState(false);

  // Share modal & row menu
  const [shareProject, setShareProject] = useState<Project | null>(null);
  const [menuId, setMenuId] = useState<string | null>(null);

  const loadProjects = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await projectsApi.list({
        filter,
        sort,
        q: query.trim() || undefined,
      });
      setProjects(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load projects.");
    } finally {
      setLoading(false);
    }
  }, [filter, sort, query]);

  useEffect(() => {
    void loadProjects();
  }, [loadProjects]);

  useEffect(() => {
    if (searchParams.get("new") === "1") {
      setEditingProject(null);
      setNameInput("");
      setDescInput("");
      setColorInput("blue");
      setModalOpen(true);
    }
  }, [searchParams]);

  const openProject = (project: Project) => {
    openProjectTab(project);
    router.push(`/projects/${project.id}`);
  };

  const openCreateModal = () => {
    setEditingProject(null);
    setNameInput("");
    setDescInput("");
    setColorInput("blue");
    setModalOpen(true);
  };

  const openEditModal = (project: Project) => {
    setMenuId(null);
    setEditingProject(project);
    setNameInput(project.name);
    setDescInput(project.description || "");
    setColorInput(project.color || "neutral");
    setModalOpen(true);
  };

  const handleSaveProject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!nameInput.trim()) return;
    setSaving(true);
    try {
      if (editingProject) {
        await projectsApi.update(editingProject.id, {
          name: nameInput.trim(),
          description: descInput.trim(),
          color: colorInput,
        });
        setModalOpen(false);
        await loadProjects();
      } else {
        const created = await projectsApi.create({
          name: nameInput.trim(),
          description: descInput.trim(),
          color: colorInput,
        });
        setModalOpen(false);
        openProject(created);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save project.");
    } finally {
      setSaving(false);
    }
  };

  const toggleStar = async (e: React.MouseEvent, project: Project) => {
    e.stopPropagation();
    await projectsApi.update(project.id, { is_starred: !project.is_starred });
    await loadProjects();
  };

  const toggleArchive = async (project: Project) => {
    setMenuId(null);
    await projectsApi.update(project.id, { is_archived: !project.is_archived });
    await loadProjects();
  };

  const handleDelete = async (project: Project) => {
    setMenuId(null);
    if (
      !window.confirm(
        locale === "vi"
          ? `Xóa vĩnh viễn Project "${project.name}"? Toàn bộ nguồn, bài viết và Board bên trong sẽ bị xóa.`
          : `Permanently delete project "${project.name}" and all its sources, articles, and boards?`,
      )
    ) {
      return;
    }
    await projectsApi.delete(project.id);
    await loadProjects();
  };

  const featured = projects.filter((p) => p.is_starred).slice(0, 4);
  const pinnedOrRecent = featured.length > 0 ? featured : projects.slice(0, 3);

  return (
    <div className="flex h-full overflow-hidden bg-[var(--bg-canvas)]">
      {/* Left Sidebar (220px) */}
      <aside className="flex w-[228px] shrink-0 flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3">
        <div className="mb-3 flex items-center gap-2 rounded-[8px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2.5 py-1.5">
          <Search className="h-3.5 w-3.5 text-[var(--text-muted)]" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={locale === "vi" ? "Tìm project..." : "Search projects..."}
            className="w-full bg-transparent text-[12px] text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none"
          />
        </div>

        <nav className="space-y-0.5 text-[13px]">
          {(
            [
              { key: "all", label: t(locale, "allProjects"), icon: FolderKanban },
              { key: "shared", label: t(locale, "sharedWithMe"), icon: Users },
              { key: "starred", label: t(locale, "starred"), icon: Star },
              { key: "archived", label: t(locale, "archived"), icon: Archive },
            ] as const
          ).map((item) => {
            const Icon = item.icon;
            const active = filter === item.key;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => setFilter(item.key)}
                className={`flex w-full items-center gap-2 rounded-[8px] px-2.5 py-2 font-medium transition-colors ${
                  active
                    ? "bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* MCP Server Ready Card */}
        <Link
          href="/settings?tab=mcp"
          className="mt-6 block rounded-[10px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3 transition-colors hover:border-[var(--border-strong)]"
        >
          <div className="flex items-center justify-between">
            <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-[0.06em] text-[var(--text-primary)]">
              <KeyRound className="h-3.5 w-3.5" />
              {t(locale, "mcpServer")}
            </span>
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
          </div>
          <p className="mt-1 font-mono text-[11px] text-[var(--text-secondary)]">
            {t(locale, "mcpReady")}
          </p>
          <p className="mt-1 text-[11px] text-[var(--text-muted)]">
            {locale === "vi" ? "Tạo token & gắn AI Agent →" : "Manage tokens & AI Agents →"}
          </p>
        </Link>

        {/* Footer */}
        <div className="mt-auto border-t border-[var(--border-subtle)] pt-3">
          <div className="flex items-center justify-between px-1">
            <div className="flex items-center gap-2">
              <span className="flex h-6 w-6 items-center justify-center rounded-[6px] bg-[var(--primary-bg)] text-[var(--primary-fg)]">
                <Layers className="h-3.5 w-3.5" />
              </span>
              <div>
                <p className="text-[12px] font-semibold leading-none">Knowledge Hub</p>
                <p className="mt-0.5 font-mono text-[10px] text-[var(--text-muted)]">v0.1.0</p>
              </div>
            </div>
            <Link
              href="/settings"
              title={t(locale, "settings")}
              className="rounded-[7px] p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
            >
              <Settings className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 overflow-y-auto px-8 py-7">
        <div className="mx-auto max-w-5xl space-y-8">
          {/* Header */}
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h1 className="text-[26px] font-bold tracking-[-0.02em]">
                {filter === "all"
                  ? t(locale, "allProjects")
                  : filter === "shared"
                    ? t(locale, "sharedWithMe")
                    : filter === "starred"
                      ? t(locale, "starred")
                      : t(locale, "archived")}
              </h1>
              <p className="mt-1 text-[13px] text-[var(--text-secondary)]">
                {locale === "vi"
                  ? "Quản lý kho lưu trữ tài liệu, bài viết liên kết kiểu Obsidian và Board trực quan."
                  : "Organize crawled storage sources, linked Markdown articles, and visual knowledge boards."}
              </p>
            </div>
            <button
              type="button"
              onClick={openCreateModal}
              className="inline-flex items-center gap-1.5 rounded-[8px] bg-[var(--primary-bg)] px-4 py-2 text-[13px] font-semibold text-[var(--primary-fg)] hover:opacity-90"
            >
              <Plus className="h-4 w-4" />
              {t(locale, "newProject")}
            </button>
          </div>

          {error ? <ErrorBanner message={error} onRetry={loadProjects} /> : null}

          {loading ? (
            <LoadingSkeleton rows={4} />
          ) : projects.length === 0 ? (
            <EmptyState
              title={locale === "vi" ? "Chưa có Project nào" : "No projects yet"}
              description={
                locale === "vi"
                  ? "Tạo Project đầu tiên để bắt đầu thu thập nguồn thông tin, viết bài và trực quan hóa kiến thức."
                  : "Create your first project to collect sources, synthesize Markdown knowledge, and map visual boards."
              }
              actionLabel={t(locale, "newProject")}
              onAction={openCreateModal}
              icon={<FolderKanban className="h-5 w-5" />}
            />
          ) : (
            <>
              {/* Pinned & Recent Cards */}
              <section>
                <p className="mb-3 text-[11px] font-bold uppercase tracking-[0.06em] text-[var(--text-muted)]">
                  {t(locale, "pinnedRecent")}
                </p>
                <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                  {pinnedOrRecent.map((project) => {
                    const accent = resolveAccentStyle(project.color, isDark);
                    return (
                      <div
                        key={project.id}
                        onClick={() => openProject(project)}
                        className="group cursor-pointer rounded-[12px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-4 transition-all hover:border-[var(--border-strong)] hover:shadow-sm"
                      >
                        <div className="mb-3 flex items-start justify-between gap-2">
                          <span
                            className="inline-flex h-8 w-8 items-center justify-center rounded-[8px] border"
                            style={{
                              backgroundColor: accent.bg,
                              borderColor: accent.border,
                              color: accent.text,
                            }}
                          >
                            <FolderKanban className="h-4 w-4" />
                          </span>
                          <button
                            type="button"
                            onClick={(e) => toggleStar(e, project)}
                            aria-label="Toggle star"
                            className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-muted)]"
                          >
                            <Star
                              className={`h-4 w-4 ${
                                project.is_starred ? "fill-amber-400 text-amber-400" : ""
                              }`}
                            />
                          </button>
                        </div>
                        <h3 className="truncate text-[15px] font-semibold text-[var(--text-primary)]">
                          {project.name}
                        </h3>
                        <p className="mt-1 line-clamp-2 min-h-[34px] text-[12px] text-[var(--text-secondary)]">
                          {project.description ||
                            (locale === "vi" ? "Chưa có mô tả." : "No description yet.")}
                        </p>
                        <div className="mt-4 flex items-center justify-between border-t border-[var(--border-subtle)] pt-3 text-[11px] text-[var(--text-muted)]">
                          <div className="flex items-center gap-3">
                            <span className="inline-flex items-center gap-1">
                              <Database className="h-3 w-3" />
                              {project.counts.sources_count}
                            </span>
                            <span className="inline-flex items-center gap-1">
                              <FileText className="h-3 w-3" />
                              {project.counts.articles_count}
                            </span>
                            <span className="inline-flex items-center gap-1">
                              <LayoutGrid className="h-3 w-3" />
                              {project.counts.boards_count}
                            </span>
                          </div>
                          <span className="rounded bg-[var(--bg-muted)] px-1.5 py-0.5 font-mono text-[10px] uppercase">
                            {project.role}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </section>

              {/* All Projects List */}
              <section>
                <div className="mb-3 flex items-center justify-between">
                  <p className="text-[11px] font-bold uppercase tracking-[0.06em] text-[var(--text-muted)]">
                    {t(locale, "projects")} ({projects.length})
                  </p>
                  <select
                    value={sort}
                    onChange={(e) => setSort(e.target.value as ProjectSort)}
                    className="rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2.5 py-1 text-[12px] text-[var(--text-secondary)]"
                  >
                    <option value="last_opened">
                      {locale === "vi" ? "Mở gần đây" : "Last opened"}
                    </option>
                    <option value="updated">
                      {locale === "vi" ? "Cập nhật gần nhất" : "Recently updated"}
                    </option>
                    <option value="name">{locale === "vi" ? "Tên A-Z" : "Name A-Z"}</option>
                  </select>
                </div>

                <div className="divide-y divide-[var(--border-subtle)] rounded-[12px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)]">
                  {projects.map((project) => {
                    const accent = resolveAccentStyle(project.color, isDark);
                    return (
                      <div
                        key={project.id}
                        onClick={() => openProject(project)}
                        className="relative flex cursor-pointer items-center justify-between gap-4 px-4 py-3 transition-colors hover:bg-[var(--bg-subtle)]"
                      >
                        <div className="flex min-w-0 items-center gap-3">
                          <span
                            className="h-2.5 w-2.5 shrink-0 rounded-full"
                            style={{ backgroundColor: accent.dot }}
                          />
                          <div className="min-w-0">
                            <div className="flex items-center gap-2">
                              <p className="truncate text-[14px] font-medium text-[var(--text-primary)]">
                                {project.name}
                              </p>
                              <span className="rounded border border-[var(--border-subtle)] px-1.5 py-0.5 font-mono text-[10px] uppercase text-[var(--text-muted)]">
                                {project.role}
                              </span>
                            </div>
                            <p className="truncate text-[12px] text-[var(--text-secondary)]">
                              {project.counts.sources_count} sources ·{" "}
                              {project.counts.articles_count} articles ·{" "}
                              {project.counts.boards_count} boards ·{" "}
                              {formatDateTime(project.updated_at, locale)}
                            </p>
                          </div>
                        </div>

                        <div
                          className="flex shrink-0 items-center gap-1"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <button
                            type="button"
                            onClick={(e) => toggleStar(e, project)}
                            className="rounded-[6px] p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-muted)]"
                          >
                            <Star
                              className={`h-4 w-4 ${
                                project.is_starred ? "fill-amber-400 text-amber-400" : ""
                              }`}
                            />
                          </button>
                          <button
                            type="button"
                            onClick={() => setShareProject(project)}
                            title={t(locale, "share")}
                            className="rounded-[6px] p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
                          >
                            <Share2 className="h-4 w-4" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setMenuId((c) => (c === project.id ? null : project.id))}
                            className="rounded-[6px] p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
                          >
                            <MoreHorizontal className="h-4 w-4" />
                          </button>
                        </div>

                        {menuId === project.id ? (
                          <div
                            onClick={(e) => e.stopPropagation()}
                            className="absolute right-4 top-12 z-20 w-44 rounded-[10px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] p-1 text-[12px] shadow-xl"
                          >
                            {project.role === "owner" || project.role === "editor" ? (
                              <button
                                type="button"
                                onClick={() => openEditModal(project)}
                                className="flex w-full items-center gap-2 rounded-[6px] px-2.5 py-1.5 text-left hover:bg-[var(--bg-muted)]"
                              >
                                <Pencil className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                                {locale === "vi" ? "Chỉnh sửa" : "Edit"}
                              </button>
                            ) : null}
                            <button
                              type="button"
                              onClick={() => {
                                setMenuId(null);
                                setShareProject(project);
                              }}
                              className="flex w-full items-center gap-2 rounded-[6px] px-2.5 py-1.5 text-left hover:bg-[var(--bg-muted)]"
                            >
                              <Share2 className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                              {t(locale, "members")}
                            </button>
                            {project.role === "owner" ? (
                              <>
                                <button
                                  type="button"
                                  onClick={() => toggleArchive(project)}
                                  className="flex w-full items-center gap-2 rounded-[6px] px-2.5 py-1.5 text-left hover:bg-[var(--bg-muted)]"
                                >
                                  <Archive className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                                  {project.is_archived
                                    ? locale === "vi"
                                      ? "Bỏ lưu trữ"
                                      : "Unarchive"
                                    : locale === "vi"
                                      ? "Lưu trữ"
                                      : "Archive"}
                                </button>
                                <button
                                  type="button"
                                  onClick={() => handleDelete(project)}
                                  className="flex w-full items-center gap-2 rounded-[6px] px-2.5 py-1.5 text-left text-[var(--danger)] hover:bg-[var(--danger-bg)]"
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                  {t(locale, "delete")}
                                </button>
                              </>
                            ) : null}
                          </div>
                        ) : null}
                      </div>
                    );
                  })}
                </div>
              </section>
            </>
          )}
        </div>
      </div>

      {/* Create / Edit Project Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={
          editingProject
            ? locale === "vi"
              ? "Chỉnh sửa Project"
              : "Edit Project"
            : t(locale, "newProject")
        }
        maxWidthClass="max-w-md"
      >
        <form onSubmit={handleSaveProject} className="space-y-4">
          <div>
            <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
              {locale === "vi" ? "Tên Project" : "Project name"}
            </label>
            <input
              type="text"
              required
              autoFocus
              value={nameInput}
              onChange={(e) => setNameInput(e.target.value)}
              placeholder="AI Architecture Research"
              className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px]"
            />
          </div>
          <div>
            <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
              {locale === "vi" ? "Mô tả" : "Description"}
            </label>
            <textarea
              rows={3}
              value={descInput}
              onChange={(e) => setDescInput(e.target.value)}
              placeholder={
                locale === "vi"
                  ? "Mục tiêu, phạm vi tài liệu và tri thức của Project..."
                  : "Goals, research focus, and workspace context..."
              }
              className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px]"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-[12px] font-medium text-[var(--text-secondary)]">
              {locale === "vi" ? "Màu nhận diện" : "Accent color"}
            </label>
            <ColorPicker value={colorInput} onChange={setColorInput} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="rounded-[8px] border border-[var(--border-strong)] px-3.5 py-1.5 text-[13px] font-medium hover:bg-[var(--bg-muted)]"
            >
              {t(locale, "cancel")}
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-[8px] bg-[var(--primary-bg)] px-4 py-1.5 text-[13px] font-semibold text-[var(--primary-fg)] hover:opacity-90 disabled:opacity-50"
            >
              {saving ? t(locale, "loading") : editingProject ? t(locale, "save") : t(locale, "create")}
            </button>
          </div>
        </form>
      </Modal>

      <ShareMembersModal
        project={shareProject}
        open={shareProject !== null}
        onClose={() => setShareProject(null)}
        onUpdated={loadProjects}
      />
    </div>
  );
}

/**
 * Authenticated Home page wrapping content in AuthGuard and Suspense.
 */
export default function HomePage() {
  return (
    <AuthGuard>
      <Suspense fallback={<LoadingSkeleton rows={5} />}>
        <HomeWorkspaceContent />
      </Suspense>
    </AuthGuard>
  );
}
