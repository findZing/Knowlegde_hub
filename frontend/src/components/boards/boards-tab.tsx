/**
 * Project Tab 4 — Hệ thống Board Trực quan (`Visual Knowledge Board`):
 * - Level-2 Folder Sidebar + Multiple Boards list
 * - React Flow interactive canvas with Select/Pan modes, Auto-Edges, Manual-Edges + Edge Notes
 * - Add Article / Source picker modals (supports cross-project!), Sticky Note, Group Frame, Auto-layout
 * - Right Inspector Panel for editing selected Node or Edge (label, note_markdown, color, line_style, arrow)
 */

"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Background,
  Controls,
  MarkerType,
  MiniMap,
  ReactFlow,
  useEdgesState,
  useNodesState,
  type Connection,
  type Edge,
  type OnNodeDrag,
} from "@xyflow/react";
import {
  Database,
  Eye,
  EyeOff,
  FileText,
  FolderPlus,
  Hand,
  LayoutGrid,
  MousePointer2,
  Plus,
  Sparkles,
  SquareDashed,
  StickyNote,
  Trash2,
  X,
} from "lucide-react";
import { useApp } from "@/context/app-context";
import { resolveAccentStyle } from "@/lib/colors";
import { t } from "@/lib/i18n";
import { FolderSidebar, type FolderFilterValue } from "@/components/folders/folder-sidebar";
import { BOARD_NODE_TYPES, type BoardFlowNode } from "@/components/boards/board-nodes";
import { ColorPicker } from "@/components/ui/color-picker";
import { Modal } from "@/components/ui/modal";
import { EmptyState, ErrorBanner, LoadingSkeleton } from "@/components/ui/states";
import { boardsApi, foldersApi, searchApi } from "@/services/api";
import type {
  BoardDetail,
  BoardEdgeItem,
  BoardNodeItem,
  BoardSummary,
  FolderNode,
  SearchHit,
} from "@/types/api";

interface BoardsTabProps {
  projectId: string;
  canWrite: boolean;
  initialBoardId?: string | null;
  sseVersion: number;
  onJumpToArticle: (articleId: string) => void;
  onJumpToSource: (sourceId: string) => void;
}

/**
 * Interactive Visual Board workspace powered by React Flow.
 */
export function BoardsTab({
  projectId,
  canWrite,
  initialBoardId = null,
  sseVersion,
  onJumpToArticle,
  onJumpToSource,
}: BoardsTabProps) {
  const { isDark, locale } = useApp();

  const [folders, setFolders] = useState<FolderNode[]>([]);
  const [boards, setBoards] = useState<BoardSummary[]>([]);
  const [selectedFolder, setSelectedFolder] = useState<FolderFilterValue>("all");
  const [activeBoard, setActiveBoard] = useState<BoardDetail | null>(null);

  const [rfNodes, setRfNodes, onNodesChange] = useNodesState<BoardFlowNode>([]);
  const [rfEdges, setRfEdges, onEdgesChange] = useEdgesState<Edge>([]);

  const [cursorMode, setCursorMode] = useState<"select" | "pan">("select");
  const [showAutoEdges, setShowAutoEdges] = useState(true);

  // Selected Node or Edge for Right Inspector Panel
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [selectedEdgeId, setSelectedEdgeId] = useState<string | null>(null);

  // Edge Inspector form state
  const [edgeLabel, setEdgeLabel] = useState("");
  const [edgeNote, setEdgeNote] = useState("");
  const [edgeColor, setEdgeColor] = useState("blue");
  const [edgeLineStyle, setEdgeLineStyle] = useState<"solid" | "dashed" | "dotted">("dashed");
  const [edgeArrow, setEdgeArrow] = useState<"end" | "both" | "none">("end");

  // Node Inspector form state
  const [nodeTitle, setNodeTitle] = useState("");
  const [nodeContent, setNodeContent] = useState("");
  const [nodeColor, setNodeColor] = useState("blue");

  // Create Board modal
  const [createBoardOpen, setCreateBoardOpen] = useState(false);
  const [newBoardName, setNewBoardName] = useState("");
  const [newBoardColor, setNewBoardColor] = useState("violet");

  // Add Article / Source picker modal
  const [pickerType, setPickerType] = useState<"article" | "source" | null>(null);
  const [pickerScope, setPickerScope] = useState<"current_project" | "my_projects" | "shared">(
    "current_project",
  );
  const [pickerQ, setPickerQ] = useState("");
  const [pickerHits, setPickerHits] = useState<SearchHit[]>([]);
  const [pickedIds, setPickedIds] = useState<string[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadList = useCallback(async () => {
    setError(null);
    try {
      const folderParam =
        selectedFolder === "all" || selectedFolder === "pinned" ? undefined : selectedFolder;
      const [fTree, bList] = await Promise.all([
        foldersApi.list(projectId, "boards"),
        boardsApi.list(projectId, { folder_id: folderParam }),
      ]);
      const filtered =
        selectedFolder === "pinned" ? bList.filter((b) => b.is_pinned) : bList;
      setFolders(fTree);
      setBoards(filtered);
      return filtered;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load boards.");
      return [];
    } finally {
      setLoading(false);
    }
  }, [projectId, selectedFolder]);

  const openBoard = useCallback(
    async (boardId: string) => {
      try {
        const detail = await boardsApi.get(projectId, boardId);
        setActiveBoard(detail);
        setSelectedNodeId(null);
        setSelectedEdgeId(null);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load board.");
      }
    },
    [projectId],
  );

  useEffect(() => {
    void loadList().then((list) => {
      if (initialBoardId) {
        void openBoard(initialBoardId);
      } else if (!activeBoard && list.length > 0) {
        void openBoard(list[0].id);
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loadList, sseVersion]);

  useEffect(() => {
    if (initialBoardId) void openBoard(initialBoardId);
  }, [initialBoardId, openBoard]);

  // Sync BoardDetail into React Flow nodes & edges
  useEffect(() => {
    if (!activeBoard) {
      setRfNodes([]);
      setRfEdges([]);
      return;
    }

    const mappedNodes: BoardFlowNode[] = activeBoard.nodes.map((n) => ({
      id: n.id,
      type: n.node_type,
      position: { x: n.pos_x, y: n.pos_y },
      data: { item: n, isDark },
      zIndex: n.node_type === "group" ? -1 : n.z_index || 1,
    }));
    setRfNodes(mappedNodes);

    const visibleAuto = showAutoEdges
      ? activeBoard.auto_edges.filter((e) => !e.is_hidden)
      : [];
    const combined: BoardEdgeItem[] = [...visibleAuto, ...activeBoard.manual_edges];

    const mappedEdges: Edge[] = combined.map((e) => {
      const accent = resolveAccentStyle(
        e.color || (e.edge_kind === "auto" ? "neutral" : "blue"),
        isDark,
      );
      const strokeDasharray =
        e.line_style === "dashed"
          ? "6 4"
          : e.line_style === "dotted"
            ? "2 4"
            : undefined;
      const baseLabel = e.label || (e.edge_kind === "auto" ? "Auto" : "");
      const displayLabel = e.note_markdown
        ? `${baseLabel ? `${baseLabel} · ` : ""}Note`
        : baseLabel;

      return {
        id: e.id,
        source: e.source_node_id,
        target: e.target_node_id,
        label: displayLabel || undefined,
        animated: false,
        style: {
          stroke: accent.dot,
          strokeWidth: e.edge_kind === "manual" ? 2 : 1.5,
          strokeDasharray,
        },
        labelStyle: {
          fill: isDark ? "#FAFAFA" : "#111111",
          fontSize: 11,
          fontWeight: 500,
        },
        labelBgStyle: {
          fill: isDark ? "#18181B" : "#FFFFFF",
          stroke: accent.border,
          strokeWidth: 1,
        },
        labelBgPadding: [6, 3] as [number, number],
        labelBgBorderRadius: 6,
        markerEnd:
          e.arrow_type === "end" || e.arrow_type === "both"
            ? { type: MarkerType.ArrowClosed, color: accent.dot }
            : undefined,
        markerStart:
          e.arrow_type === "both"
            ? { type: MarkerType.ArrowClosed, color: accent.dot }
            : undefined,
      };
    });
    setRfEdges(mappedEdges);
  }, [activeBoard, isDark, showAutoEdges, setRfNodes, setRfEdges]);

  const allBoardEdges = useMemo(() => {
    if (!activeBoard) return [];
    return [...activeBoard.auto_edges, ...activeBoard.manual_edges];
  }, [activeBoard]);

  const selectedNode: BoardNodeItem | null = useMemo(
    () => activeBoard?.nodes.find((n) => n.id === selectedNodeId) ?? null,
    [activeBoard, selectedNodeId],
  );

  const selectedEdge: BoardEdgeItem | null = useMemo(
    () => allBoardEdges.find((e) => e.id === selectedEdgeId) ?? null,
    [allBoardEdges, selectedEdgeId],
  );

  // Sync Inspector inputs when selection changes
  useEffect(() => {
    if (selectedNode) {
      setNodeTitle(selectedNode.title || "");
      setNodeContent(selectedNode.content_markdown || "");
      setNodeColor(selectedNode.color || "blue");
    }
  }, [selectedNode]);

  useEffect(() => {
    if (selectedEdge) {
      setEdgeLabel(selectedEdge.label || "");
      setEdgeNote(selectedEdge.note_markdown || "");
      setEdgeColor(selectedEdge.color || "blue");
      setEdgeLineStyle(selectedEdge.line_style || "dashed");
      setEdgeArrow(selectedEdge.arrow_type || "end");
    }
  }, [selectedEdge]);

  // Search modal for adding Articles / Sources to Board
  useEffect(() => {
    if (!pickerType) return;
    const timer = setTimeout(async () => {
      try {
        const res = await searchApi.search({
          q: pickerQ.trim() || "a",
          scope: pickerScope,
          project_id: projectId,
          types: pickerType,
          limit: 30,
        });
        setPickerHits(res.items);
      } catch {
        setPickerHits([]);
      }
    }, 150);
    return () => clearTimeout(timer);
  }, [pickerType, pickerQ, pickerScope, projectId]);

  const handleConnect = useCallback(
    async (connection: Connection) => {
      if (!activeBoard || !canWrite || !connection.source || !connection.target) return;
      try {
        const created = await boardsApi.createEdge(projectId, activeBoard.id, {
          source_node_id: connection.source,
          target_node_id: connection.target,
          label: "relates to",
          line_style: "dashed",
          arrow_type: "end",
          color: "blue",
        });
        const refreshed = await boardsApi.get(projectId, activeBoard.id);
        setActiveBoard(refreshed);
        setSelectedNodeId(null);
        setSelectedEdgeId(created.id);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to create edge.");
      }
    },
    [activeBoard, canWrite, projectId],
  );

  const handleNodeDragStop: OnNodeDrag<BoardFlowNode> = useCallback(
    async (_e, node) => {
      if (!activeBoard || !canWrite) return;
      try {
        const updated = await boardsApi.batchUpdateNodes(projectId, activeBoard.id, [
          { id: node.id, pos_x: Math.round(node.position.x), pos_y: Math.round(node.position.y) },
        ]);
        setActiveBoard(updated);
      } catch {
        // Keep local drag position until next sync
      }
    },
    [activeBoard, canWrite, projectId],
  );

  const handleAddPickedNodes = async () => {
    if (!activeBoard || !pickerType || pickedIds.length === 0) return;
    const baseCount = activeBoard.nodes.length;
    const payload = pickedIds.map((refId, idx) => ({
      node_type: pickerType,
      article_id: pickerType === "article" ? refId : undefined,
      source_id: pickerType === "source" ? refId : undefined,
      pos_x: 80 + ((baseCount + idx) % 4) * 290,
      pos_y: 80 + Math.floor((baseCount + idx) / 4) * 180,
    }));
    const updated = await boardsApi.addNodes(projectId, activeBoard.id, payload);
    setActiveBoard(updated);
    setPickedIds([]);
    setPickerType(null);
    await loadList();
  };

  const handleAddUtilityNode = async (kind: "sticky_note" | "group") => {
    if (!activeBoard || !canWrite) return;
    const offset = (activeBoard.nodes.length % 5) * 40;
    const updated = await boardsApi.addNodes(projectId, activeBoard.id, [
      {
        node_type: kind,
        title: kind === "sticky_note" ? "Idea Note" : "Topic Group",
        content_markdown: kind === "sticky_note" ? "Capture synthesis notes..." : undefined,
        color: kind === "sticky_note" ? "amber" : "slate",
        pos_x: 120 + offset,
        pos_y: 120 + offset,
        width: kind === "group" ? 420 : 220,
        height: kind === "group" ? 280 : 140,
      },
    ]);
    setActiveBoard(updated);
    await loadList();
  };

  const handleAutoLayout = async () => {
    if (!activeBoard || !canWrite || activeBoard.nodes.length === 0) return;
    const updates = activeBoard.nodes.map((n, idx) => ({
      id: n.id,
      pos_x: 80 + (idx % 3) * 310,
      pos_y: 80 + Math.floor(idx / 3) * 200,
    }));
    const updated = await boardsApi.batchUpdateNodes(projectId, activeBoard.id, updates);
    setActiveBoard(updated);
  };

  const handleSaveNodeInspector = async () => {
    if (!activeBoard || !selectedNode || !canWrite) return;
    const updated = await boardsApi.batchUpdateNodes(projectId, activeBoard.id, [
      {
        id: selectedNode.id,
        title:
          selectedNode.node_type === "sticky_note" || selectedNode.node_type === "group"
            ? nodeTitle
            : undefined,
        content_markdown: selectedNode.node_type === "sticky_note" ? nodeContent : undefined,
        color: nodeColor,
      },
    ]);
    setActiveBoard(updated);
  };

  const handleRemoveNode = async () => {
    if (!activeBoard || !selectedNode || !canWrite) return;
    await boardsApi.removeNode(projectId, activeBoard.id, selectedNode.id);
    setSelectedNodeId(null);
    const refreshed = await boardsApi.get(projectId, activeBoard.id);
    setActiveBoard(refreshed);
    await loadList();
  };

  const handleSaveEdgeInspector = async (hideAuto = false) => {
    if (!activeBoard || !selectedEdge || !canWrite) return;
    const targetEdgeId = selectedEdge.persisted_edge_id || selectedEdge.id;
    await boardsApi.updateEdge(projectId, activeBoard.id, targetEdgeId, {
      edge_kind: selectedEdge.edge_kind === "auto" ? "auto_override" : "manual",
      source_node_id: selectedEdge.source_node_id,
      target_node_id: selectedEdge.target_node_id,
      label: edgeLabel.trim(),
      note_markdown: edgeNote,
      color: edgeColor,
      line_style: edgeLineStyle,
      arrow_type: edgeArrow,
      is_hidden: hideAuto ? true : selectedEdge.is_hidden,
    });
    const refreshed = await boardsApi.get(projectId, activeBoard.id);
    setActiveBoard(refreshed);
    if (hideAuto) setSelectedEdgeId(null);
  };

  const handleDeleteEdge = async () => {
    if (!activeBoard || !selectedEdge || !canWrite) return;
    const targetEdgeId = selectedEdge.persisted_edge_id || selectedEdge.id;
    await boardsApi.deleteEdge(projectId, activeBoard.id, targetEdgeId);
    setSelectedEdgeId(null);
    const refreshed = await boardsApi.get(projectId, activeBoard.id);
    setActiveBoard(refreshed);
  };

  const handleCreateBoard = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newBoardName.trim()) return;
    const created = await boardsApi.create(projectId, {
      name: newBoardName.trim(),
      color: newBoardColor,
      folder_id:
        selectedFolder !== "all" && selectedFolder !== "pinned" && selectedFolder !== "unfiled"
          ? selectedFolder
          : null,
    });
    setNewBoardName("");
    setCreateBoardOpen(false);
    await loadList();
    setActiveBoard(created);
  };

  return (
    <div className="flex h-full overflow-hidden">
      {/* Level-2 Folder Sidebar + Boards List */}
      <FolderSidebar
        projectId={projectId}
        module="boards"
        folders={folders}
        selectedFolder={selectedFolder}
        onSelectFolder={setSelectedFolder}
        onFoldersChanged={loadList}
        canWrite={canWrite}
      >
        <div className="mb-2 flex items-center justify-between px-1">
          <span className="text-[10px] font-bold uppercase tracking-[0.06em] text-[var(--text-muted)]">
            Boards ({boards.length})
          </span>
          {canWrite ? (
            <button
              type="button"
              onClick={() => setCreateBoardOpen(true)}
              title={t(locale, "newBoard")}
              className="rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
            >
              <FolderPlus className="h-3.5 w-3.5" />
            </button>
          ) : null}
        </div>
        <div className="space-y-0.5">
          {boards.map((b) => {
            const active = activeBoard?.id === b.id;
            const accent = resolveAccentStyle(b.color, isDark);
            return (
              <button
                key={b.id}
                type="button"
                onClick={() => openBoard(b.id)}
                className={`flex w-full items-center justify-between gap-2 rounded-[7px] px-2 py-1.5 text-left text-[12px] transition-colors ${
                  active
                    ? "bg-[var(--bg-canvas)] font-semibold text-[var(--text-primary)] shadow-xs ring-1 ring-[var(--border-subtle)]"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
                }`}
              >
                <div className="flex min-w-0 items-center gap-2">
                  <span
                    className="h-2 w-2 shrink-0 rounded-full"
                    style={{ backgroundColor: accent.dot }}
                  />
                  <span className="truncate">{b.name}</span>
                </div>
                <span className="font-mono text-[10px] text-[var(--text-muted)]">
                  {b.nodes_count}
                </span>
              </button>
            );
          })}
        </div>
      </FolderSidebar>

      {/* Main Canvas Area */}
      <div className="relative flex min-w-0 flex-1 flex-col overflow-hidden bg-[var(--bg-canvas)]">
        {error ? (
          <div className="p-3">
            <ErrorBanner message={error} onRetry={() => setError(null)} retryLabel="Dismiss" />
          </div>
        ) : null}

        {loading && !activeBoard ? (
          <LoadingSkeleton rows={5} />
        ) : !activeBoard ? (
          <div className="flex flex-1 items-center justify-center p-8">
            <EmptyState
              title={locale === "vi" ? "Chưa có Board trực quan nào" : "No Visual Boards yet"}
              description={
                locale === "vi"
                  ? "Tạo Board để kéo thả bài viết, tự động hiện các liên kết có sẵn và thêm liên kết thủ công có ghi chú."
                  : "Create a Visual Board to arrange articles, see automatic knowledge links, and draw annotated connections."
              }
              actionLabel={canWrite ? t(locale, "newBoard") : undefined}
              onAction={canWrite ? () => setCreateBoardOpen(true) : undefined}
              icon={<LayoutGrid className="h-5 w-5" />}
            />
          </div>
        ) : (
          <>
            {/* Planx-style Whiteboard Top Toolbar */}
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-4 py-2 text-[12px]">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-[var(--text-primary)]">{activeBoard.name}</span>
                <span className="font-mono text-[10px] text-[var(--text-muted)]">
                  {activeBoard.nodes.length} nodes · {activeBoard.auto_edges.length} auto ·{" "}
                  {activeBoard.manual_edges.length} manual
                </span>
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                {/* Select | Pan */}
                <div className="inline-flex rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-0.5">
                  <button
                    type="button"
                    onClick={() => setCursorMode("select")}
                    className={`inline-flex items-center gap-1 rounded px-2 py-1 text-[11px] font-medium ${
                      cursorMode === "select"
                        ? "bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                        : "text-[var(--text-secondary)]"
                    }`}
                  >
                    <MousePointer2 className="h-3 w-3" />
                    {t(locale, "selectMode")}
                  </button>
                  <button
                    type="button"
                    onClick={() => setCursorMode("pan")}
                    className={`inline-flex items-center gap-1 rounded px-2 py-1 text-[11px] font-medium ${
                      cursorMode === "pan"
                        ? "bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                        : "text-[var(--text-secondary)]"
                    }`}
                  >
                    <Hand className="h-3 w-3" />
                    {t(locale, "panMode")}
                  </button>
                </div>

                {canWrite ? (
                  <>
                    <button
                      type="button"
                      onClick={() => {
                        setPickerType("article");
                        setPickedIds([]);
                        setPickerQ("");
                      }}
                      className="inline-flex items-center gap-1 rounded-[7px] bg-[var(--primary-bg)] px-2.5 py-1 text-[11px] font-semibold text-[var(--primary-fg)] hover:opacity-90"
                    >
                      <Plus className="h-3 w-3" />
                      Article
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setPickerType("source");
                        setPickedIds([]);
                        setPickerQ("");
                      }}
                      className="inline-flex items-center gap-1 rounded-[7px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-2.5 py-1 text-[11px] font-medium hover:bg-[var(--bg-muted)]"
                    >
                      <Database className="h-3 w-3" />
                      Source
                    </button>
                    <button
                      type="button"
                      onClick={() => handleAddUtilityNode("sticky_note")}
                      className="inline-flex items-center gap-1 rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1 text-[11px] hover:bg-[var(--bg-muted)]"
                    >
                      <StickyNote className="h-3 w-3" />
                      Note
                    </button>
                    <button
                      type="button"
                      onClick={() => handleAddUtilityNode("group")}
                      className="inline-flex items-center gap-1 rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1 text-[11px] hover:bg-[var(--bg-muted)]"
                    >
                      <SquareDashed className="h-3 w-3" />
                      Group
                    </button>
                    <button
                      type="button"
                      onClick={handleAutoLayout}
                      className="inline-flex items-center gap-1 rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1 text-[11px] hover:bg-[var(--bg-muted)]"
                    >
                      <Sparkles className="h-3 w-3" />
                      {t(locale, "autoLayout")}
                    </button>
                  </>
                ) : null}

                <button
                  type="button"
                  onClick={() => setShowAutoEdges((v) => !v)}
                  className="inline-flex items-center gap-1 rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1 text-[11px] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                >
                  {showAutoEdges ? (
                    <Eye className="h-3 w-3" />
                  ) : (
                    <EyeOff className="h-3 w-3" />
                  )}
                  {t(locale, "showAutoEdges")}
                </button>
              </div>
            </div>

            {/* React Flow Canvas */}
            <div className="relative flex-1">
              <ReactFlow
                nodes={rfNodes}
                edges={rfEdges}
                nodeTypes={BOARD_NODE_TYPES}
                onNodesChange={onNodesChange}
                onEdgesChange={onEdgesChange}
                onConnect={handleConnect}
                onNodeDragStop={handleNodeDragStop}
                onNodeClick={(_e, node) => {
                  setSelectedEdgeId(null);
                  setSelectedNodeId(node.id);
                }}
                onEdgeClick={(_e, edge) => {
                  setSelectedNodeId(null);
                  setSelectedEdgeId(edge.id);
                }}
                onPaneClick={() => {
                  setSelectedNodeId(null);
                  setSelectedEdgeId(null);
                }}
                panOnDrag={cursorMode === "pan"}
                selectionOnDrag={cursorMode === "select"}
                fitView
              >
                <Background gap={18} size={1} color={isDark ? "#27272A" : "#E4E4E7"} />
                <Controls />
                <MiniMap
                  nodeColor={isDark ? "#52525B" : "#A1A1AA"}
                  maskColor={isDark ? "rgba(9,9,11,0.65)" : "rgba(255,255,255,0.65)"}
                />
              </ReactFlow>
            </div>
          </>
        )}
      </div>

      {/* Right Inspector Panel (Node or Edge selected) */}
      {selectedNode || selectedEdge ? (
        <aside className="flex w-[310px] shrink-0 flex-col border-l border-[var(--border-strong)] bg-[var(--bg-canvas)]">
          <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-4 py-3">
            <span className="text-[11px] font-bold uppercase tracking-[0.06em] text-[var(--text-muted)]">
              {selectedEdge
                ? selectedEdge.edge_kind === "auto"
                  ? "Auto-Edge Inspector"
                  : "Manual-Edge Inspector"
                : `${selectedNode?.node_type} Inspector`}
            </span>
            <button
              type="button"
              onClick={() => {
                setSelectedNodeId(null);
                setSelectedEdgeId(null);
              }}
              className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-muted)]"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto p-4 text-[12px]">
            {selectedEdge ? (
              <>
                <div>
                  <label className="mb-1 block font-medium text-[var(--text-secondary)]">
                    {locale === "vi" ? "Nhãn ngắn trên liên kết" : "Edge label"}
                  </label>
                  <input
                    type="text"
                    disabled={!canWrite}
                    value={edgeLabel}
                    onChange={(e) => setEdgeLabel(e.target.value)}
                    placeholder="e.g. supports / contradicts / builds on"
                    className="w-full rounded-[7px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-2.5 py-1.5"
                  />
                </div>

                <div>
                  <label className="mb-1 block font-medium text-[var(--text-secondary)]">
                    {locale === "vi" ? "Ghi chú liên kết (Edge Note)" : "Edge Note (Markdown)"}
                  </label>
                  <textarea
                    rows={5}
                    disabled={!canWrite}
                    value={edgeNote}
                    onChange={(e) => setEdgeNote(e.target.value)}
                    placeholder={
                      locale === "vi"
                        ? "Giải thích chi tiết mối quan hệ giữa hai bài viết/nguồn..."
                        : "Document why these two nodes are connected..."
                    }
                    className="w-full rounded-[7px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] p-2.5 font-mono text-[11px]"
                  />
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block text-[11px] text-[var(--text-secondary)]">
                      Line Style
                    </label>
                    <select
                      disabled={!canWrite}
                      value={edgeLineStyle}
                      onChange={(e) =>
                        setEdgeLineStyle(e.target.value as "solid" | "dashed" | "dotted")
                      }
                      className="w-full rounded-[7px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-2 py-1.5"
                    >
                      <option value="solid">Solid</option>
                      <option value="dashed">Dashed</option>
                      <option value="dotted">Dotted</option>
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] text-[var(--text-secondary)]">
                      Arrow
                    </label>
                    <select
                      disabled={!canWrite}
                      value={edgeArrow}
                      onChange={(e) => setEdgeArrow(e.target.value as "end" | "both" | "none")}
                      className="w-full rounded-[7px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-2 py-1.5"
                    >
                      <option value="end">One-way →</option>
                      <option value="both">Two-way ↔</option>
                      <option value="none">None —</option>
                    </select>
                  </div>
                </div>

                <div>
                  <label className="mb-1.5 block text-[11px] text-[var(--text-secondary)]">
                    Color
                  </label>
                  <ColorPicker value={edgeColor} onChange={setEdgeColor} compact />
                </div>

                {canWrite ? (
                  <div className="space-y-2 border-t border-[var(--border-subtle)] pt-3">
                    <button
                      type="button"
                      onClick={() => handleSaveEdgeInspector(false)}
                      className="w-full rounded-[8px] bg-[var(--primary-bg)] py-2 font-semibold text-[var(--primary-fg)] hover:opacity-90"
                    >
                      {t(locale, "save")}
                    </button>
                    {selectedEdge.edge_kind === "auto" ? (
                      <button
                        type="button"
                        onClick={() => handleSaveEdgeInspector(true)}
                        className="w-full rounded-[8px] border border-[var(--border-strong)] py-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)]"
                      >
                        Hide Auto-Edge on this Board
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={handleDeleteEdge}
                        className="inline-flex w-full items-center justify-center gap-1.5 rounded-[8px] border border-[var(--danger-border)] py-1.5 font-medium text-[var(--danger)] hover:bg-[var(--danger-bg)]"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Delete Manual Edge
                      </button>
                    )}
                  </div>
                ) : null}
              </>
            ) : selectedNode ? (
              <>
                {selectedNode.node_type === "sticky_note" || selectedNode.node_type === "group" ? (
                  <div>
                    <label className="mb-1 block font-medium text-[var(--text-secondary)]">
                      Title
                    </label>
                    <input
                      type="text"
                      disabled={!canWrite}
                      value={nodeTitle}
                      onChange={(e) => setNodeTitle(e.target.value)}
                      className="w-full rounded-[7px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-2.5 py-1.5"
                    />
                  </div>
                ) : (
                  <div>
                    <p className="font-semibold text-[var(--text-primary)]">{selectedNode.title}</p>
                    {selectedNode.summary ? (
                      <p className="mt-1 text-[11px] text-[var(--text-secondary)]">
                        {selectedNode.summary}
                      </p>
                    ) : null}
                  </div>
                )}

                {selectedNode.node_type === "sticky_note" ? (
                  <div>
                    <label className="mb-1 block font-medium text-[var(--text-secondary)]">
                      Content
                    </label>
                    <textarea
                      rows={5}
                      disabled={!canWrite}
                      value={nodeContent}
                      onChange={(e) => setNodeContent(e.target.value)}
                      className="w-full rounded-[7px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] p-2.5 text-[12px]"
                    />
                  </div>
                ) : null}

                <div>
                  <label className="mb-1.5 block text-[11px] text-[var(--text-secondary)]">
                    Node Color
                  </label>
                  <ColorPicker value={nodeColor} onChange={setNodeColor} compact />
                </div>

                {selectedNode.article_id && selectedNode.ref_status === "valid" ? (
                  <button
                    type="button"
                    onClick={() => onJumpToArticle(selectedNode.article_id!)}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-[8px] border border-[var(--border-strong)] py-1.5 font-medium hover:bg-[var(--bg-muted)]"
                  >
                    <FileText className="h-3.5 w-3.5" />
                    Open Original Article
                  </button>
                ) : null}

                {selectedNode.source_id && selectedNode.ref_status === "valid" ? (
                  <button
                    type="button"
                    onClick={() => onJumpToSource(selectedNode.source_id!)}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-[8px] border border-[var(--border-strong)] py-1.5 font-medium hover:bg-[var(--bg-muted)]"
                  >
                    <Database className="h-3.5 w-3.5" />
                    Open Original Source
                  </button>
                ) : null}

                {canWrite ? (
                  <div className="space-y-2 border-t border-[var(--border-subtle)] pt-3">
                    <button
                      type="button"
                      onClick={handleSaveNodeInspector}
                      className="w-full rounded-[8px] bg-[var(--primary-bg)] py-2 font-semibold text-[var(--primary-fg)] hover:opacity-90"
                    >
                      {t(locale, "save")}
                    </button>
                    <button
                      type="button"
                      onClick={handleRemoveNode}
                      className="inline-flex w-full items-center justify-center gap-1.5 rounded-[8px] border border-[var(--danger-border)] py-1.5 font-medium text-[var(--danger)] hover:bg-[var(--danger-bg)]"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Remove from Board
                    </button>
                    <p className="text-[10px] text-[var(--text-muted)]">
                      {locale === "vi"
                        ? "Chỉ gỡ khỏi Board này, không xóa bài viết hoặc nguồn gốc."
                        : "Removes node from this board only; original article/source is preserved."}
                    </p>
                  </div>
                ) : null}
              </>
            ) : null}
          </div>
        </aside>
      ) : null}

      {/* Create Board Modal */}
      <Modal
        open={createBoardOpen}
        onClose={() => setCreateBoardOpen(false)}
        title={t(locale, "newBoard")}
        maxWidthClass="max-w-md"
      >
        <form onSubmit={handleCreateBoard} className="space-y-4">
          <div>
            <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
              {locale === "vi" ? "Tên Board" : "Board name"}
            </label>
            <input
              type="text"
              required
              autoFocus
              value={newBoardName}
              onChange={(e) => setNewBoardName(e.target.value)}
              placeholder="Concept Map — Q4 Research"
              className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px]"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-[12px] font-medium text-[var(--text-secondary)]">
              {locale === "vi" ? "Màu nhận diện" : "Accent color"}
            </label>
            <ColorPicker value={newBoardColor} onChange={setNewBoardColor} />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setCreateBoardOpen(false)}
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

      {/* Add Article / Source Picker Modal */}
      <Modal
        open={pickerType !== null}
        onClose={() => setPickerType(null)}
        title={
          pickerType === "article"
            ? locale === "vi"
              ? "Chọn bài viết để thêm lên Board"
              : "Add Articles to Board"
            : locale === "vi"
              ? "Chọn nguồn lưu trữ để thêm lên Board"
              : "Add Storage Sources to Board"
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
                onClick={() => setPickerScope(sc.key)}
                className={`rounded-[7px] px-2.5 py-1 font-medium ${
                  pickerScope === sc.key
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
            value={pickerQ}
            onChange={(e) => setPickerQ(e.target.value)}
            placeholder="Search..."
            className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px]"
          />

          <div className="max-h-64 space-y-1.5 overflow-y-auto">
            {pickerHits.length === 0 ? (
              <p className="py-6 text-center text-[12px] text-[var(--text-muted)]">
                No matching items found.
              </p>
            ) : (
              pickerHits.map((hit) => {
                const checked = pickedIds.includes(hit.id);
                return (
                  <label
                    key={hit.id}
                    className="flex cursor-pointer items-center justify-between gap-2 rounded-[8px] border border-[var(--border-subtle)] px-3 py-2 text-[12px] hover:bg-[var(--bg-subtle)]"
                  >
                    <div className="flex min-w-0 items-center gap-2.5">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) =>
                          setPickedIds((prev) =>
                            e.target.checked
                              ? [...prev, hit.id]
                              : prev.filter((id) => id !== hit.id),
                          )
                        }
                      />
                      <div className="min-w-0">
                        <p className="truncate font-medium">{hit.title}</p>
                        <p className="truncate text-[11px] text-[var(--text-muted)]">
                          {hit.project_name}
                        </p>
                      </div>
                    </div>
                  </label>
                );
              })
            )}
          </div>

          <div className="flex justify-end gap-2 border-t border-[var(--border-subtle)] pt-3">
            <button
              type="button"
              onClick={() => setPickerType(null)}
              className="rounded-[8px] border border-[var(--border-strong)] px-3 py-1.5 text-[12px]"
            >
              {t(locale, "cancel")}
            </button>
            <button
              type="button"
              disabled={pickedIds.length === 0}
              onClick={handleAddPickedNodes}
              className="rounded-[8px] bg-[var(--primary-bg)] px-4 py-1.5 text-[12px] font-semibold text-[var(--primary-fg)] disabled:opacity-50"
            >
              Add ({pickedIds.length})
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
