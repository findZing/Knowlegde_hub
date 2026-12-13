/**
 * Interactive Obsidian-style Force-Directed Knowledge Graph (SVG).
 * Supports drag-to-move nodes, pan/zoom canvas, hover neighbor highlight,
 * color-coded Article vs Source nodes, Cross-Project dashed ring, and click navigation.
 */

"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { Maximize2, ZoomIn, ZoomOut } from "lucide-react";
import { useApp } from "@/context/app-context";
import { resolveAccentStyle } from "@/lib/colors";
import type { GraphNodeDTO, GraphPayload } from "@/types/api";

interface PositionedNode extends GraphNodeDTO {
  x: number;
  y: number;
}

interface KnowledgeGraphProps {
  graph: GraphPayload;
  activeNodeId?: string | null;
  height?: number;
  onNodeClick?: (node: GraphNodeDTO) => void;
  compact?: boolean;
}

/**
 * Deterministic force-layout relaxation computing clean 2D coordinates for graph nodes.
 */
function computeInitialLayout(
  graph: GraphPayload,
  width: number,
  height: number,
  activeNodeId?: string | null,
): Record<string, { x: number; y: number }> {
  const cx = width / 2;
  const cy = height / 2;
  const n = graph.nodes.length;
  const pos: Record<string, { x: number; y: number }> = {};

  if (n === 0) return pos;

  const radius = Math.min(width, height) * 0.34;
  graph.nodes.forEach((node, idx) => {
    if (node.id === activeNodeId) {
      pos[node.id] = { x: cx, y: cy };
    } else {
      const angle = (2 * Math.PI * idx) / Math.max(n, 1) - Math.PI / 2;
      pos[node.id] = {
        x: cx + Math.cos(angle) * radius,
        y: cy + Math.sin(angle) * radius,
      };
    }
  });

  // Lightweight spring-repulsion relaxation (45 iterations)
  const ids = graph.nodes.map((node) => node.id);
  const k = Math.sqrt((width * height) / Math.max(n, 1)) * 0.45;
  for (let iter = 0; iter < 45; iter += 1) {
    const disp: Record<string, { dx: number; dy: number }> = {};
    for (const id of ids) disp[id] = { dx: 0, dy: 0 };

    // Pairwise repulsion
    for (let i = 0; i < ids.length; i += 1) {
      for (let j = i + 1; j < ids.length; j += 1) {
        const u = ids[i];
        const v = ids[j];
        const dx = pos[u].x - pos[v].x;
        const dy = pos[u].y - pos[v].y;
        const dist = Math.hypot(dx, dy) || 0.01;
        const force = (k * k) / dist;
        const fx = (dx / dist) * force * 0.12;
        const fy = (dy / dist) * force * 0.12;
        disp[u].dx += fx;
        disp[u].dy += fy;
        disp[v].dx -= fx;
        disp[v].dy -= fy;
      }
    }

    // Edge attraction
    for (const edge of graph.edges) {
      const a = pos[edge.source_id];
      const b = pos[edge.target_id];
      if (!a || !b) continue;
      const dx = a.x - b.x;
      const dy = a.y - b.y;
      const dist = Math.hypot(dx, dy) || 0.01;
      const force = (dist * dist) / Math.max(k, 1);
      const fx = (dx / dist) * force * 0.03;
      const fy = (dy / dist) * force * 0.03;
      disp[edge.source_id].dx -= fx;
      disp[edge.source_id].dy -= fy;
      disp[edge.target_id].dx += fx;
      disp[edge.target_id].dy += fy;
    }

    // Center gravity
    for (const id of ids) {
      if (id === activeNodeId) continue;
      disp[id].dx += (cx - pos[id].x) * 0.04;
      disp[id].dy += (cy - pos[id].y) * 0.04;
      const mag = Math.hypot(disp[id].dx, disp[id].dy) || 1;
      const step = Math.min(mag, 16);
      pos[id].x = Math.max(36, Math.min(width - 36, pos[id].x + (disp[id].dx / mag) * step));
      pos[id].y = Math.max(36, Math.min(height - 36, pos[id].y + (disp[id].dy / mag) * step));
    }
  }

  return pos;
}

/**
 * Interactive SVG Knowledge Graph component for Local Article Graph and Global Project Graph.
 */
export function KnowledgeGraph({
  graph,
  activeNodeId,
  height = 340,
  onNodeClick,
  compact = false,
}: KnowledgeGraphProps) {
  const { isDark, locale } = useApp();
  const width = 560;
  const svgRef = useRef<SVGSVGElement | null>(null);

  const [positions, setPositions] = useState<Record<string, { x: number; y: number }>>({});
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragNodeId, setDragNodeId] = useState<string | null>(null);
  const [isPanning, setIsPanning] = useState(false);
  const panOriginRef = useRef<{ x: number; y: number; px: number; py: number }>({
    x: 0,
    y: 0,
    px: 0,
    py: 0,
  });

  const graphSignature = useMemo(
    () =>
      `${graph.nodes.map((n) => n.id).join(",")}|${graph.edges.map((e) => e.id).join(",")}|${activeNodeId ?? ""}`,
    [graph, activeNodeId],
  );

  useEffect(() => {
    setPositions(computeInitialLayout(graph, width, height, activeNodeId));
    setZoom(1);
    setPan({ x: 0, y: 0 });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [graphSignature, height]);

  const positionedNodes = useMemo<PositionedNode[]>(
    () =>
      graph.nodes.map((node) => ({
        ...node,
        x: positions[node.id]?.x ?? width / 2,
        y: positions[node.id]?.y ?? height / 2,
      })),
    [graph.nodes, positions, height],
  );

  const nodeById = useMemo(() => {
    const map = new Map<string, PositionedNode>();
    for (const node of positionedNodes) map.set(node.id, node);
    return map;
  }, [positionedNodes]);

  const connectedToHover = useMemo(() => {
    if (!hoveredId) return null;
    const set = new Set<string>([hoveredId]);
    for (const e of graph.edges) {
      if (e.source_id === hoveredId) set.add(e.target_id);
      if (e.target_id === hoveredId) set.add(e.source_id);
    }
    return set;
  }, [hoveredId, graph.edges]);

  const screenToGraphCoords = (clientX: number, clientY: number) => {
    const svg = svgRef.current;
    if (!svg) return { x: width / 2, y: height / 2 };
    const rect = svg.getBoundingClientRect();
    const sx = ((clientX - rect.left) / rect.width) * width;
    const sy = ((clientY - rect.top) / rect.height) * height;
    return {
      x: (sx - pan.x) / zoom,
      y: (sy - pan.y) / zoom,
    };
  };

  const handleMouseMove = (e: React.MouseEvent<SVGSVGElement>) => {
    if (dragNodeId) {
      const pt = screenToGraphCoords(e.clientX, e.clientY);
      setPositions((prev) => ({ ...prev, [dragNodeId]: pt }));
    } else if (isPanning) {
      const dx = e.clientX - panOriginRef.current.x;
      const dy = e.clientY - panOriginRef.current.y;
      setPan({ x: panOriginRef.current.px + dx, y: panOriginRef.current.py + dy });
    }
  };

  const handleMouseUp = () => {
    setDragNodeId(null);
    setIsPanning(false);
  };

  if (graph.nodes.length === 0) {
    return (
      <div
        className="flex flex-col items-center justify-center rounded-[10px] border border-dashed border-[var(--border-subtle)] bg-[var(--bg-subtle)] text-center"
        style={{ height }}
      >
        <p className="text-[12px] font-medium text-[var(--text-secondary)]">
          {locale === "vi" ? "Chưa có liên kết đồ thị" : "No graph nodes yet"}
        </p>
        <p className="mt-1 max-w-[220px] text-[11px] text-[var(--text-muted)]">
          {locale === "vi"
            ? "Gõ [[ trong bài viết để nối bài viết hoặc trích dẫn nguồn lưu trữ."
            : "Type [[ in an article to link articles or cite Storage sources."}
        </p>
      </div>
    );
  }

  return (
    <div
      className="relative overflow-hidden rounded-[10px] border border-[var(--border-subtle)] bg-[var(--bg-subtle)] select-none"
      style={{ height }}
    >
      {/* Controls */}
      <div className="absolute right-2 top-2 z-10 flex items-center gap-1 rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/90 p-0.5 backdrop-blur-xs">
        <button
          type="button"
          onClick={() => setZoom((z) => Math.min(2.4, +(z + 0.2).toFixed(2)))}
          title="Zoom in"
          className="rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
        >
          <ZoomIn className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          onClick={() => setZoom((z) => Math.max(0.5, +(z - 0.2).toFixed(2)))}
          title="Zoom out"
          className="rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
        >
          <ZoomOut className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          onClick={() => {
            setZoom(1);
            setPan({ x: 0, y: 0 });
          }}
          title="Reset view"
          className="rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
        >
          <Maximize2 className="h-3.5 w-3.5" />
        </button>
      </div>

      {/* Legend */}
      {!compact ? (
        <div className="absolute bottom-2 left-2 z-10 flex items-center gap-3 rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/90 px-2.5 py-1 text-[10px] text-[var(--text-secondary)] backdrop-blur-xs">
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-[var(--text-primary)]" />
            Article
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rotate-45 border border-[var(--text-primary)] bg-[var(--bg-canvas)]" />
            Source
          </span>
        </div>
      ) : null}

      <svg
        ref={svgRef}
        viewBox={`0 0 ${width} ${height}`}
        className={`h-full w-full ${isPanning ? "cursor-grabbing" : "cursor-grab"}`}
        onMouseDown={(e) => {
          if (e.target === svgRef.current) {
            setIsPanning(true);
            panOriginRef.current = { x: e.clientX, y: e.clientY, px: pan.x, py: pan.y };
          }
        }}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
      >
        <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
          {/* Edges */}
          {graph.edges.map((edge) => {
            const src = nodeById.get(edge.source_id);
            const tgt = nodeById.get(edge.target_id);
            if (!src || !tgt) return null;
            const highlighted =
              !connectedToHover ||
              (connectedToHover.has(edge.source_id) && connectedToHover.has(edge.target_id));
            return (
              <line
                key={edge.id}
                x1={src.x}
                y1={src.y}
                x2={tgt.x}
                y2={tgt.y}
                stroke={isDark ? "#52525B" : "#A1A1AA"}
                strokeWidth={highlighted ? 1.5 : 1}
                strokeDasharray={edge.link_kind === "footnote" ? "4 3" : undefined}
                opacity={highlighted ? 0.85 : 0.2}
              />
            );
          })}

          {/* Nodes */}
          {positionedNodes.map((node) => {
            const isActive = node.id === activeNodeId;
            const isDimmed = connectedToHover !== null && !connectedToHover.has(node.id);
            const accent = resolveAccentStyle(node.color, isDark);
            const r = isActive ? 11 : Math.min(10, 6 + Math.min(node.degree, 4));
            const fillColor =
              node.status === "broken"
                ? "#DC2626"
                : node.status === "restricted"
                  ? "#71717A"
                  : accent.dot;

            return (
              <g
                key={node.id}
                transform={`translate(${node.x}, ${node.y})`}
                opacity={isDimmed ? 0.25 : 1}
                className="cursor-pointer"
                onMouseEnter={() => setHoveredId(node.id)}
                onMouseLeave={() => setHoveredId(null)}
                onMouseDown={(e) => {
                  e.stopPropagation();
                  setDragNodeId(node.id);
                }}
                onClick={(e) => {
                  e.stopPropagation();
                  onNodeClick?.(node);
                }}
              >
                {node.is_cross_project ? (
                  <circle
                    r={r + 4}
                    fill="none"
                    stroke={fillColor}
                    strokeWidth={1.2}
                    strokeDasharray="3 2"
                  />
                ) : null}

                {node.node_type === "source" ? (
                  <rect
                    x={-r * 0.8}
                    y={-r * 0.8}
                    width={r * 1.6}
                    height={r * 1.6}
                    rx={2}
                    transform="rotate(45)"
                    fill={isDark ? "#09090B" : "#FFFFFF"}
                    stroke={fillColor}
                    strokeWidth={2.2}
                  />
                ) : (
                  <circle
                    r={r}
                    fill={fillColor}
                    stroke={isActive ? (isDark ? "#FAFAFA" : "#111111") : "transparent"}
                    strokeWidth={isActive ? 2.5 : 0}
                  />
                )}

                <text
                  y={r + 13}
                  textAnchor="middle"
                  fontSize={compact ? 9.5 : 10.5}
                  fontWeight={isActive || hoveredId === node.id ? 600 : 500}
                  fill={isDark ? "#E4E4E7" : "#27272A"}
                  className="pointer-events-none"
                >
                  {node.title.length > 22 ? `${node.title.slice(0, 21)}…` : node.title}
                </text>
              </g>
            );
          })}
        </g>
      </svg>
    </div>
  );
}
