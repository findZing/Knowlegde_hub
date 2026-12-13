/**
 * Custom React Flow Node renderers for Knowledge Hub Visual Board:
 * - ArticleNode (`article`)
 * - SourceNode (`source`)
 * - StickyNoteNode (`sticky_note`)
 * - GroupFrameNode (`group`)
 */

"use client";

import React, { memo } from "react";
import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import { AlertTriangle, Database, FileText, GitBranch, Lock, StickyNote } from "lucide-react";
import { resolveAccentStyle } from "@/lib/colors";
import type { BoardNodeItem } from "@/types/api";

export interface BoardFlowNodeData extends Record<string, unknown> {
  item: BoardNodeItem;
  isDark: boolean;
}

export type BoardFlowNode = Node<BoardFlowNodeData>;

const HANDLE_CLASS =
  "!h-2.5 !w-2.5 !border-2 !border-[var(--bg-canvas)] !bg-[var(--text-primary)]";

/**
 * Custom Article Node displaying accent bar, status badge, title, summary, and link count.
 */
export const ArticleBoardNode = memo(function ArticleBoardNode({
  data,
  selected,
}: NodeProps<BoardFlowNode>) {
  const { item, isDark } = data;
  const accent = resolveAccentStyle(item.color || "blue", isDark);
  const broken = item.ref_status === "broken";
  const restricted = item.ref_status === "restricted";

  return (
    <div
      className={`w-[248px] overflow-hidden rounded-[10px] border bg-[var(--bg-canvas)] text-[var(--text-primary)] shadow-sm transition-shadow ${
        selected ? "ring-2 ring-[var(--text-primary)]" : ""
      }`}
      style={{ borderColor: broken ? "#DC2626" : accent.border }}
    >
      <Handle type="target" position={Position.Left} className={HANDLE_CLASS} />
      <Handle type="source" position={Position.Right} className={HANDLE_CLASS} />
      <Handle type="target" position={Position.Top} id="top" className={HANDLE_CLASS} />
      <Handle type="source" position={Position.Bottom} id="bottom" className={HANDLE_CLASS} />

      <div
        className="flex items-center justify-between border-b px-3 py-1.5 text-[10px] font-semibold uppercase tracking-wide"
        style={{
          backgroundColor: accent.bg,
          borderColor: accent.border,
          color: accent.text,
        }}
      >
        <span className="inline-flex items-center gap-1">
          <FileText className="h-3 w-3" />
          {item.is_cross_project ? "Cross-Project Article" : "Article"}
        </span>
        {broken ? (
          <AlertTriangle className="h-3.5 w-3.5 text-[var(--danger)]" />
        ) : restricted ? (
          <Lock className="h-3.5 w-3.5 text-[var(--text-muted)]" />
        ) : (
          <span className="inline-flex items-center gap-0.5 font-mono">
            <GitBranch className="h-2.5 w-2.5" />
            {item.links_count}
          </span>
        )}
      </div>

      <div className="p-3">
        <p className="line-clamp-2 text-[13px] font-semibold leading-snug">
          {item.title || "Untitled Article"}
        </p>
        {item.summary ? (
          <p className="mt-1 line-clamp-2 text-[11px] text-[var(--text-secondary)]">
            {item.summary}
          </p>
        ) : null}
      </div>
    </div>
  );
});

/**
 * Custom Storage Source Node displaying type pill, title, and source date.
 */
export const SourceBoardNode = memo(function SourceBoardNode({
  data,
  selected,
}: NodeProps<BoardFlowNode>) {
  const { item, isDark } = data;
  const accent = resolveAccentStyle(item.color || "emerald", isDark);

  return (
    <div
      className={`w-[236px] rounded-[10px] border border-dashed bg-[var(--bg-canvas)] p-3 text-[var(--text-primary)] shadow-sm ${
        selected ? "ring-2 ring-[var(--text-primary)]" : ""
      }`}
      style={{ borderColor: accent.border }}
    >
      <Handle type="target" position={Position.Left} className={HANDLE_CLASS} />
      <Handle type="source" position={Position.Right} className={HANDLE_CLASS} />

      <div className="mb-1.5 flex items-center justify-between text-[10px]">
        <span
          className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 font-mono font-semibold uppercase"
          style={{ backgroundColor: accent.bg, color: accent.text }}
        >
          <Database className="h-2.5 w-2.5" />
          {item.source_type || "SOURCE"}
        </span>
        {item.source_published_at ? (
          <span className="text-[var(--text-muted)]">
            {item.source_published_at.slice(0, 10)}
          </span>
        ) : null}
      </div>
      <p className="line-clamp-2 text-[12px] font-semibold">{item.title || "Storage Source"}</p>
    </div>
  );
});

/**
 * Custom Sticky Note Node tinted with adaptive accent color (default Amber).
 */
export const StickyBoardNode = memo(function StickyBoardNode({
  data,
  selected,
}: NodeProps<BoardFlowNode>) {
  const { item, isDark } = data;
  const accent = resolveAccentStyle(item.color || "amber", isDark);

  return (
    <div
      className={`min-h-[110px] w-[220px] rounded-[10px] border p-3 shadow-sm ${
        selected ? "ring-2 ring-[var(--text-primary)]" : ""
      }`}
      style={{
        backgroundColor: accent.bg,
        borderColor: accent.border,
        color: accent.text,
      }}
    >
      <Handle type="target" position={Position.Left} className={HANDLE_CLASS} />
      <Handle type="source" position={Position.Right} className={HANDLE_CLASS} />
      <div className="mb-1 flex items-center gap-1 text-[10px] font-bold uppercase tracking-wide opacity-80">
        <StickyNote className="h-3 w-3" />
        {item.title || "Note"}
      </div>
      <p className="whitespace-pre-wrap text-[12px] leading-relaxed">
        {item.content_markdown || "Click to edit note in inspector..."}
      </p>
    </div>
  );
});

/**
 * Custom Group Frame Node for visual clustering on the canvas.
 */
export const GroupBoardNode = memo(function GroupBoardNode({
  data,
  selected,
}: NodeProps<BoardFlowNode>) {
  const { item, isDark } = data;
  const accent = resolveAccentStyle(item.color || "slate", isDark);

  return (
    <div
      className={`rounded-[12px] border-2 border-dashed p-3 ${
        selected ? "ring-2 ring-[var(--text-primary)]" : ""
      }`}
      style={{
        width: Math.max(item.width || 360, 260),
        height: Math.max(item.height || 240, 180),
        backgroundColor: accent.bg,
        borderColor: accent.border,
      }}
    >
      <Handle type="target" position={Position.Left} className={HANDLE_CLASS} />
      <Handle type="source" position={Position.Right} className={HANDLE_CLASS} />
      <p
        className="text-[11px] font-bold uppercase tracking-[0.06em]"
        style={{ color: accent.text }}
      >
        {item.title || "Group"}
      </p>
    </div>
  );
});

export const BOARD_NODE_TYPES = {
  article: ArticleBoardNode,
  source: SourceBoardNode,
  sticky_note: StickyBoardNode,
  group: GroupBoardNode,
};
