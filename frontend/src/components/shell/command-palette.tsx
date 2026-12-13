/**
 * Global Command Palette (`Cmd/Ctrl + K`) searching across Projects, Storage Sources,
 * Articles, and Visual Boards with keyboard navigation.
 */

"use client";

import React, { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Database, FileText, FolderKanban, LayoutGrid, Search, X } from "lucide-react";
import { useApp } from "@/context/app-context";
import { resolveAccentStyle } from "@/lib/colors";
import { t } from "@/lib/i18n";
import { searchApi } from "@/services/api";
import type { SearchHit } from "@/types/api";

/**
 * Global search dialog triggered by `Cmd/Ctrl + K`.
 */
export function CommandPalette() {
  const router = useRouter();
  const { commandOpen, setCommandOpen, isDark, locale, user } = useApp();
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<SearchHit[]>([]);
  const [loading, setLoading] = useState(false);
  const [activeIdx, setActiveIdx] = useState(0);
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (commandOpen) {
      setQuery("");
      setHits([]);
      setActiveIdx(0);
      setTimeout(() => inputRef.current?.focus(), 30);
    }
  }, [commandOpen]);

  useEffect(() => {
    if (!commandOpen || !user) return;
    const trimmed = query.trim();
    if (!trimmed) {
      setHits([]);
      return;
    }

    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const res = await searchApi.search({ q: trimmed, scope: "all", limit: 20 });
        setHits(res.items);
        setActiveIdx(0);
      } catch {
        setHits([]);
      } finally {
        setLoading(false);
      }
    }, 180);

    return () => clearTimeout(timer);
  }, [commandOpen, query, user]);

  if (!commandOpen) return null;

  const navigateHit = (hit: SearchHit) => {
    setCommandOpen(false);
    if (hit.entity_type === "project") {
      router.push(`/projects/${hit.project_id}`);
    } else if (hit.entity_type === "source") {
      router.push(`/projects/${hit.project_id}?tab=storage&source=${hit.id}`);
    } else if (hit.entity_type === "article") {
      router.push(`/projects/${hit.project_id}?tab=articles&article=${hit.id}`);
    } else if (hit.entity_type === "board") {
      router.push(`/projects/${hit.project_id}?tab=boards&board=${hit.id}`);
    }
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Escape") {
      setCommandOpen(false);
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIdx((i) => Math.min(i + 1, Math.max(hits.length - 1, 0)));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIdx((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter" && hits[activeIdx]) {
      e.preventDefault();
      navigateHit(hits[activeIdx]);
    }
  };

  const renderIcon = (type: SearchHit["entity_type"]) => {
    switch (type) {
      case "project":
        return <FolderKanban className="h-4 w-4" />;
      case "source":
        return <Database className="h-4 w-4" />;
      case "article":
        return <FileText className="h-4 w-4" />;
      case "board":
        return <LayoutGrid className="h-4 w-4" />;
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/50 px-4 pt-[12vh] backdrop-blur-[1px]"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) setCommandOpen(false);
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        className="w-full max-w-xl overflow-hidden rounded-[12px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] shadow-2xl"
        onKeyDown={onKeyDown}
      >
        <div className="flex items-center gap-2.5 border-b border-[var(--border-subtle)] px-4 py-3">
          <Search className="h-4 w-4 text-[var(--text-muted)]" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t(locale, "commandPaletteHint")}
            className="w-full bg-transparent text-[14px] text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none"
          />
          <button
            type="button"
            onClick={() => setCommandOpen(false)}
            className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-muted)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="max-h-[55vh] overflow-y-auto p-2">
          {loading ? (
            <p className="px-3 py-6 text-center text-[13px] text-[var(--text-muted)]">
              {t(locale, "loading")}
            </p>
          ) : !query.trim() ? (
            <p className="px-3 py-6 text-center text-[12px] text-[var(--text-muted)]">
              {locale === "vi"
                ? "Nhập từ khóa để tìm xuyên suốt mọi Project, Nguồn lưu trữ, Bài viết và Board."
                : "Type to search across all accessible Projects, Storage sources, Articles, and Boards."}
            </p>
          ) : hits.length === 0 ? (
            <p className="px-3 py-6 text-center text-[13px] text-[var(--text-muted)]">
              {locale === "vi" ? "Không tìm thấy kết quả phù hợp." : "No matching items found."}
            </p>
          ) : (
            <div className="space-y-1">
              {hits.map((hit, idx) => {
                const accent = resolveAccentStyle(hit.color, isDark);
                const selected = idx === activeIdx;
                return (
                  <button
                    key={`${hit.entity_type}-${hit.id}`}
                    type="button"
                    onClick={() => navigateHit(hit)}
                    onMouseEnter={() => setActiveIdx(idx)}
                    className={`flex w-full items-center justify-between gap-3 rounded-[8px] px-3 py-2 text-left transition-colors ${
                      selected ? "bg-[var(--bg-muted)]" : "hover:bg-[var(--bg-subtle)]"
                    }`}
                  >
                    <div className="flex min-w-0 items-center gap-2.5">
                      <span
                        className="flex h-7 w-7 shrink-0 items-center justify-center rounded-[7px] border"
                        style={{
                          backgroundColor: accent.bg,
                          borderColor: accent.border,
                          color: accent.text,
                        }}
                      >
                        {renderIcon(hit.entity_type)}
                      </span>
                      <div className="min-w-0">
                        <p className="truncate text-[13px] font-medium text-[var(--text-primary)]">
                          {hit.title}
                        </p>
                        {hit.snippet ? (
                          <p className="truncate text-[11px] text-[var(--text-secondary)]">
                            {hit.snippet}
                          </p>
                        ) : null}
                      </div>
                    </div>
                    <div className="flex shrink-0 items-center gap-1.5">
                      <span className="rounded-[5px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-1.5 py-0.5 text-[10px] font-medium uppercase text-[var(--text-muted)]">
                        {hit.entity_type}
                      </span>
                      <span className="max-w-[110px] truncate text-[11px] text-[var(--text-secondary)]">
                        {hit.project_name}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
