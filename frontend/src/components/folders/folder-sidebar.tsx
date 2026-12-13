/**
 * Reusable Level-2 Left Folder Sidebar (`240px`, collapsible) shared across
 * Storage, Articles, and Visual Board tabs. Supports nested folders, custom accent colors,
 * create/rename/recolor/delete (move_to_parent vs cascade_items), and optional item list below.
 */

"use client";

import React, { useState } from "react";
import {
  ChevronDown,
  ChevronRight,
  Folder,
  FolderOpen,
  FolderPlus,
  Inbox,
  Layers,
  MoreHorizontal,
  PanelLeftClose,
  PanelLeftOpen,
  Pin,
  Search,
  Trash2,
} from "lucide-react";
import { useApp } from "@/context/app-context";
import { resolveAccentStyle } from "@/lib/colors";
import { t } from "@/lib/i18n";
import { ColorPicker } from "@/components/ui/color-picker";
import { Modal } from "@/components/ui/modal";
import { foldersApi } from "@/services/api";
import type { FolderModule, FolderNode } from "@/types/api";

export type FolderFilterValue = "all" | "pinned" | "unfiled" | string;

interface FolderSidebarProps {
  projectId: string;
  module: FolderModule;
  folders: FolderNode[];
  selectedFolder: FolderFilterValue;
  onSelectFolder: (value: FolderFilterValue) => void;
  onFoldersChanged: () => Promise<unknown> | void;
  canWrite: boolean;
  children?: React.ReactNode;
}

/**
 * Collapsible nested folder sidebar for Storage, Articles, and Visual Board modules.
 */
export function FolderSidebar({
  projectId,
  module,
  folders,
  selectedFolder,
  onSelectFolder,
  onFoldersChanged,
  canWrite,
  children,
}: FolderSidebarProps) {
  const { isDark, locale } = useApp();
  const [collapsed, setCollapsed] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [menuFolderId, setMenuFolderId] = useState<string | null>(null);

  // Create / Edit folder modal state
  const [modalMode, setModalMode] = useState<"create" | "edit" | null>(null);
  const [editingFolder, setEditingFolder] = useState<FolderNode | null>(null);
  const [parentId, setParentId] = useState<string | null>(null);
  const [nameInput, setNameInput] = useState("");
  const [colorInput, setColorInput] = useState("neutral");
  const [saving, setSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Delete folder modal state
  const [deletingFolder, setDeletingFolder] = useState<FolderNode | null>(null);
  const [deleteMode, setDeleteMode] = useState<"move_to_parent" | "cascade_items">(
    "move_to_parent",
  );

  if (collapsed) {
    return (
      <div className="flex w-10 shrink-0 flex-col items-center border-r border-[var(--border-subtle)] bg-[var(--bg-subtle)] py-2.5">
        <button
          type="button"
          onClick={() => setCollapsed(false)}
          title="Expand folders"
          className="rounded-[7px] p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
        >
          <PanelLeftOpen className="h-4 w-4" />
        </button>
      </div>
    );
  }

  const openCreateModal = (pid: string | null = null) => {
    setModalMode("create");
    setEditingFolder(null);
    setParentId(pid);
    setNameInput("");
    setColorInput("blue");
    setErrorMsg(null);
    setMenuFolderId(null);
  };

  const openEditModal = (folder: FolderNode) => {
    setModalMode("edit");
    setEditingFolder(folder);
    setParentId(folder.parent_id);
    setNameInput(folder.name);
    setColorInput(folder.color || "neutral");
    setErrorMsg(null);
    setMenuFolderId(null);
  };

  const handleSaveFolder = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!nameInput.trim()) return;
    setSaving(true);
    setErrorMsg(null);
    try {
      if (modalMode === "create") {
        await foldersApi.create(projectId, {
          module,
          parent_id: parentId,
          name: nameInput.trim(),
          color: colorInput,
        });
        if (parentId) {
          setExpanded((prev) => ({ ...prev, [parentId]: true }));
        }
      } else if (modalMode === "edit" && editingFolder) {
        await foldersApi.update(projectId, editingFolder.id, {
          name: nameInput.trim(),
          color: colorInput,
        });
      }
      setModalMode(null);
      await onFoldersChanged();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to save folder.");
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteFolder = async () => {
    if (!deletingFolder) return;
    setSaving(true);
    try {
      await foldersApi.delete(projectId, deletingFolder.id, deleteMode);
      if (selectedFolder === deletingFolder.id) {
        onSelectFolder("all");
      }
      setDeletingFolder(null);
      await onFoldersChanged();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to delete folder.");
    } finally {
      setSaving(false);
    }
  };

  const filterTree = (nodes: FolderNode[], q: string): FolderNode[] => {
    if (!q.trim()) return nodes;
    const lower = q.trim().toLowerCase();
    return nodes.flatMap((node) => {
      const matchedChildren = filterTree(node.children, q);
      if (node.name.toLowerCase().includes(lower) || matchedChildren.length > 0) {
        return [{ ...node, children: matchedChildren }];
      }
      return [];
    });
  };

  const visibleFolders = filterTree(folders, searchTerm);

  const renderNode = (node: FolderNode, depth = 0) => {
    const isSelected = selectedFolder === node.id;
    const hasChildren = node.children.length > 0;
    const isExpanded = expanded[node.id] ?? true;
    const accent = resolveAccentStyle(node.color, isDark);

    return (
      <div key={node.id}>
        <div
          className={`group relative flex items-center justify-between rounded-[7px] px-2 py-1.5 text-[12px] transition-colors ${
            isSelected
              ? "bg-[var(--primary-bg)] font-medium text-[var(--primary-fg)]"
              : "text-[var(--text-primary)] hover:bg-[var(--bg-muted)]"
          }`}
          style={{ paddingLeft: `${8 + depth * 14}px` }}
        >
          <div className="flex min-w-0 flex-1 items-center gap-1.5">
            {hasChildren ? (
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  setExpanded((prev) => ({ ...prev, [node.id]: !isExpanded }));
                }}
                className="rounded p-0.5 opacity-70 hover:opacity-100"
              >
                {isExpanded ? (
                  <ChevronDown className="h-3 w-3" />
                ) : (
                  <ChevronRight className="h-3 w-3" />
                )}
              </button>
            ) : (
              <span className="w-4" />
            )}
            <button
              type="button"
              onClick={() => onSelectFolder(node.id)}
              className="flex min-w-0 flex-1 items-center gap-1.5 text-left"
            >
              {isSelected ? (
                <FolderOpen className="h-3.5 w-3.5 shrink-0" />
              ) : (
                <Folder className="h-3.5 w-3.5 shrink-0" style={{ color: accent.dot }} />
              )}
              <span className="truncate">{node.name}</span>
            </button>
          </div>

          <div className="flex shrink-0 items-center gap-1">
            <span
              className={`font-mono text-[10px] ${
                isSelected ? "opacity-80" : "text-[var(--text-muted)]"
              }`}
            >
              {node.item_count}
            </span>
            {canWrite ? (
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  setMenuFolderId((cur) => (cur === node.id ? null : node.id));
                }}
                className={`rounded p-0.5 opacity-0 transition-opacity group-hover:opacity-100 ${
                  menuFolderId === node.id ? "opacity-100" : ""
                }`}
              >
                <MoreHorizontal className="h-3.5 w-3.5" />
              </button>
            ) : null}
          </div>

          {menuFolderId === node.id ? (
            <div className="absolute right-1 top-8 z-30 w-40 rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] p-1 text-[12px] text-[var(--text-primary)] shadow-lg">
              <button
                type="button"
                onClick={() => openCreateModal(node.id)}
                className="flex w-full items-center gap-2 rounded-[6px] px-2 py-1.5 text-left hover:bg-[var(--bg-muted)]"
              >
                <FolderPlus className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                {locale === "vi" ? "Thư mục con" : "New subfolder"}
              </button>
              <button
                type="button"
                onClick={() => openEditModal(node)}
                className="flex w-full items-center gap-2 rounded-[6px] px-2 py-1.5 text-left hover:bg-[var(--bg-muted)]"
              >
                <Folder className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                {locale === "vi" ? "Đổi tên & màu" : "Rename / Color"}
              </button>
              <button
                type="button"
                onClick={() => {
                  setMenuFolderId(null);
                  setDeleteMode("move_to_parent");
                  setDeletingFolder(node);
                }}
                className="flex w-full items-center gap-2 rounded-[6px] px-2 py-1.5 text-left text-[var(--danger)] hover:bg-[var(--danger-bg)]"
              >
                <Trash2 className="h-3.5 w-3.5" />
                {t(locale, "delete")}
              </button>
            </div>
          ) : null}
        </div>

        {hasChildren && isExpanded ? (
          <div className="mt-0.5 space-y-0.5">
            {node.children.map((child) => renderNode(child, depth + 1))}
          </div>
        ) : null}
      </div>
    );
  };

  return (
    <aside className="flex w-[240px] shrink-0 flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-subtle)]">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-3 py-2.5">
        <span className="text-[11px] font-bold uppercase tracking-[0.06em] text-[var(--text-muted)]">
          {locale === "vi" ? "Thư mục" : "Folders"}
        </span>
        <div className="flex items-center gap-1">
          {canWrite ? (
            <button
              type="button"
              onClick={() => openCreateModal(null)}
              title={t(locale, "newFolder")}
              className="rounded-[6px] p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
            >
              <FolderPlus className="h-3.5 w-3.5" />
            </button>
          ) : null}
          <button
            type="button"
            onClick={() => setCollapsed(true)}
            title="Collapse sidebar"
            className="rounded-[6px] p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
          >
            <PanelLeftClose className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Quick folder filter */}
      <div className="px-2.5 pt-2">
        <div className="flex items-center gap-1.5 rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1">
          <Search className="h-3 w-3 text-[var(--text-muted)]" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder={locale === "vi" ? "Lọc thư mục..." : "Filter folders..."}
            className="w-full bg-transparent text-[11px] text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none"
          />
        </div>
      </div>

      {/* Special smart views */}
      <div className="space-y-0.5 px-2 pt-2">
        {(
          [
            { key: "all", label: t(locale, "allItems"), icon: Layers },
            { key: "pinned", label: t(locale, "pinned"), icon: Pin },
            { key: "unfiled", label: t(locale, "unfiled"), icon: Inbox },
          ] as const
        ).map((item) => {
          const Icon = item.icon;
          const active = selectedFolder === item.key;
          return (
            <button
              key={item.key}
              type="button"
              onClick={() => onSelectFolder(item.key)}
              className={`flex w-full items-center gap-2 rounded-[7px] px-2.5 py-1.5 text-[12px] transition-colors ${
                active
                  ? "bg-[var(--primary-bg)] font-medium text-[var(--primary-fg)]"
                  : "text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              <span>{item.label}</span>
            </button>
          );
        })}
      </div>

      {/* Folder Tree */}
      <div className="mt-2 flex-1 overflow-y-auto px-2 pb-3">
        <div className="space-y-0.5">
          {visibleFolders.length === 0 ? (
            <p className="px-2 py-3 text-[11px] text-[var(--text-muted)]">
              {locale === "vi" ? "Chưa có thư mục nào." : "No folders yet."}
            </p>
          ) : (
            visibleFolders.map((node) => renderNode(node, 0))
          )}
        </div>

        {/* Optional list of Articles or Boards below folders */}
        {children ? (
          <div className="mt-3 border-t border-[var(--border-subtle)] pt-3">{children}</div>
        ) : null}
      </div>

      {/* Create / Edit Folder Modal */}
      <Modal
        open={modalMode !== null}
        onClose={() => setModalMode(null)}
        title={
          modalMode === "create"
            ? parentId
              ? locale === "vi"
                ? "Tạo thư mục con"
                : "New Subfolder"
              : t(locale, "newFolder")
            : locale === "vi"
              ? "Chỉnh sửa thư mục"
              : "Edit Folder"
        }
        maxWidthClass="max-w-md"
      >
        <form onSubmit={handleSaveFolder} className="space-y-4">
          {errorMsg ? (
            <p className="rounded-[8px] border border-[var(--danger-border)] bg-[var(--danger-bg)] px-3 py-2 text-[12px] text-[var(--danger)]">
              {errorMsg}
            </p>
          ) : null}
          <div>
            <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
              {locale === "vi" ? "Tên thư mục" : "Folder name"}
            </label>
            <input
              type="text"
              required
              autoFocus
              value={nameInput}
              onChange={(e) => setNameInput(e.target.value)}
              placeholder={locale === "vi" ? "VD: Tài liệu nghiên cứu" : "e.g. Research Papers"}
              className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px] text-[var(--text-primary)] focus:outline-none focus:ring-1 focus:ring-[var(--text-primary)]"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-[12px] font-medium text-[var(--text-secondary)]">
              {locale === "vi" ? "Màu thư mục" : "Folder color"}
            </label>
            <ColorPicker value={colorInput} onChange={setColorInput} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setModalMode(null)}
              className="rounded-[8px] border border-[var(--border-strong)] px-3 py-1.5 text-[13px] font-medium hover:bg-[var(--bg-muted)]"
            >
              {t(locale, "cancel")}
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-[8px] bg-[var(--primary-bg)] px-3.5 py-1.5 text-[13px] font-medium text-[var(--primary-fg)] hover:opacity-90 disabled:opacity-50"
            >
              {saving ? t(locale, "loading") : t(locale, "save")}
            </button>
          </div>
        </form>
      </Modal>

      {/* Delete Folder Modal */}
      <Modal
        open={deletingFolder !== null}
        onClose={() => setDeletingFolder(null)}
        title={locale === "vi" ? "Xóa thư mục" : "Delete Folder"}
        subtitle={deletingFolder?.name}
        maxWidthClass="max-w-md"
      >
        <div className="space-y-4">
          <div className="space-y-2 text-[13px]">
            <label className="flex cursor-pointer items-start gap-2.5 rounded-[8px] border border-[var(--border-subtle)] p-3 hover:bg-[var(--bg-subtle)]">
              <input
                type="radio"
                name="deleteMode"
                checked={deleteMode === "move_to_parent"}
                onChange={() => setDeleteMode("move_to_parent")}
                className="mt-0.5"
              />
              <div>
                <p className="font-medium text-[var(--text-primary)]">
                  {locale === "vi"
                    ? "Giữ dữ liệu — chuyển lên thư mục cha (An toàn)"
                    : "Keep items — move to parent folder (Safe)"}
                </p>
                <p className="text-[12px] text-[var(--text-secondary)]">
                  {locale === "vi"
                    ? "Các mục và thư mục con bên trong được giữ nguyên."
                    : "Items and subfolders are preserved and moved up one level."}
                </p>
              </div>
            </label>
            <label className="flex cursor-pointer items-start gap-2.5 rounded-[8px] border border-[var(--danger-border)] p-3 hover:bg-[var(--danger-bg)]">
              <input
                type="radio"
                name="deleteMode"
                checked={deleteMode === "cascade_items"}
                onChange={() => setDeleteMode("cascade_items")}
                className="mt-0.5"
              />
              <div>
                <p className="font-medium text-[var(--danger)]">
                  {locale === "vi"
                    ? "Xóa toàn bộ thư mục con và mục bên trong"
                    : "Cascade delete subfolders and items"}
                </p>
                <p className="text-[12px] text-[var(--text-secondary)]">
                  {locale === "vi"
                    ? "Hành động này không thể hoàn tác."
                    : "This action cannot be undone."}
                </p>
              </div>
            </label>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setDeletingFolder(null)}
              className="rounded-[8px] border border-[var(--border-strong)] px-3 py-1.5 text-[13px] font-medium hover:bg-[var(--bg-muted)]"
            >
              {t(locale, "cancel")}
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={handleDeleteFolder}
              className="rounded-[8px] bg-[var(--danger)] px-3.5 py-1.5 text-[13px] font-medium text-white hover:opacity-90 disabled:opacity-50"
            >
              {t(locale, "delete")}
            </button>
          </div>
        </div>
      </Modal>
    </aside>
  );
}
