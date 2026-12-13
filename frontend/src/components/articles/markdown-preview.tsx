/**
 * Real-time Markdown Preview component with:
 * - Wiki-link chips (`[[article:id|label]]`, `[[source:id|label]]`) with Valid / Broken / Restricted badges
 * - Footnote superscript anchors (`[^1]`) + automatic bottom Footnotes section linked to Storage
 * - Authenticated `/api/v1/media/...` image preview support
 */

"use client";

import React, { useEffect, useMemo, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { AlertTriangle, Database, FileText, Lock } from "lucide-react";
import { useApp } from "@/context/app-context";
import { getAccessToken } from "@/lib/api-client";
import { resolveAccentStyle } from "@/lib/colors";
import { getApiBaseUrl } from "@/lib/env";
import type { FootnoteItem, ResolvedLink } from "@/types/api";

interface MarkdownPreviewProps {
  markdown: string;
  resolvedLinks: ResolvedLink[];
  footnotes: FootnoteItem[];
  onNavigateArticle?: (projectId: string | null, articleId: string) => void;
  onNavigateSource?: (projectId: string | null, sourceId: string) => void;
}

const WIKILINK_RE = /\[\[(article|source):([0-9a-fA-F-]+)(?:\|([^\]]+))?\]\]/g;
const FOOTNOTE_DEF_LINE_RE = /^\[\^([^\]]+)\]:\s*(.+)$/gm;

/**
 * Authenticated `<img>` wrapper so private `/api/v1/media/{id}` images display smoothly.
 */
function AuthenticatedImage({ src, alt }: { src?: string; alt?: string }) {
  const [blobSrc, setBlobSrc] = useState<string | null>(null);
  const isBackendMedia = Boolean(src && src.startsWith("/api/v1/media/"));

  useEffect(() => {
    if (!isBackendMedia || !src) return;
    let active = true;
    let objUrl: string | null = null;
    const token = getAccessToken();
    const fullUrl = `${getApiBaseUrl().replace(/\/api\/v1$/, "")}${src}`;

    fetch(fullUrl, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
      .then((r) => (r.ok ? r.blob() : null))
      .then((blob) => {
        if (!active || !blob) return;
        objUrl = URL.createObjectURL(blob);
        setBlobSrc(objUrl);
      })
      .catch(() => {
        // Fallback silently
      });

    return () => {
      active = false;
      if (objUrl) URL.revokeObjectURL(objUrl);
    };
  }, [isBackendMedia, src]);

  const effectiveSrc = isBackendMedia ? blobSrc || "" : src || "";
  if (!effectiveSrc) {
    return (
      <span className="inline-block rounded border border-[var(--border-subtle)] bg-[var(--bg-muted)] px-2 py-1 text-[11px] text-[var(--text-muted)]">
        {alt || "Image"}
      </span>
    );
  }
  return <img src={effectiveSrc} alt={alt || ""} className="max-h-[420px] rounded-[8px]" />;
}

/**
 * Live Markdown Preview component synchronizing with the Articles Markdown editor.
 */
export function MarkdownPreview({
  markdown,
  resolvedLinks,
  footnotes,
  onNavigateArticle,
  onNavigateSource,
}: MarkdownPreviewProps) {
  const { isDark, locale } = useApp();

  const resolvedMap = useMemo(() => {
    const m = new Map<string, ResolvedLink>();
    for (const lnk of resolvedLinks) {
      m.set(`${lnk.target_type}:${lnk.raw_target_id}`, lnk);
    }
    return m;
  }, [resolvedLinks]);

  // Extract inline footnotes locally so live preview updates instantaneously before save completes
  const liveFootnotes = useMemo(() => {
    const parsed: Array<{ key: string; rawText: string; sourceId: string | null }> = [];
    const seen = new Set<string>();
    for (const fn of footnotes) {
      seen.add(fn.key);
      parsed.push({ key: fn.key, rawText: fn.raw_text, sourceId: fn.source_id });
    }
    FOOTNOTE_DEF_LINE_RE.lastIndex = 0;
    let m: RegExpExecArray | null;
    while ((m = FOOTNOTE_DEF_LINE_RE.exec(markdown)) !== null) {
      const key = m[1].trim();
      if (!seen.has(key)) {
        seen.add(key);
        const text = m[2].trim();
        const srcMatch = text.match(/\[\[source:([0-9a-fA-F-]+)(?:\|[^\]]+)?\]\]/);
        parsed.push({ key, rawText: text, sourceId: srcMatch ? srcMatch[1] : null });
      }
    }
    return parsed;
  }, [markdown, footnotes]);

  // Preprocess wiki-links into kh-link:// markdown links so ReactMarkdown renders custom chips cleanly
  const preprocessedMarkdown = useMemo(() => {
    const withoutFootnoteDefs = markdown.replace(FOOTNOTE_DEF_LINE_RE, "").trimEnd();
    return withoutFootnoteDefs.replace(
      WIKILINK_RE,
      (_full, targetType: string, targetId: string, label?: string) => {
        const display = (label || targetId.slice(0, 8)).replace(/\]/g, "\\]");
        return `[${display}](kh-link://${targetType}/${targetId})`;
      },
    );
  }, [markdown]);

  if (!markdown.trim()) {
    return (
      <div className="flex h-full items-center justify-center p-8 text-center text-[13px] text-[var(--text-muted)]">
        {locale === "vi"
          ? "Bắt đầu gõ Markdown ở khung bên trái để xem bản xem trước trực tiếp."
          : "Start writing Markdown in the editor to see the live preview."}
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto px-6 py-5">
      <div className="kh-prose mx-auto max-w-3xl">
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          urlTransform={(url) => url}
          components={{
            img: ({ src, alt }) => (
              <AuthenticatedImage src={typeof src === "string" ? src : undefined} alt={alt} />
            ),
            a: ({ href, children }) => {
              if (href && href.startsWith("kh-link://")) {
                const rest = href.slice("kh-link://".length);
                const [targetType, targetId] = rest.split("/");
                const meta = resolvedMap.get(`${targetType}:${targetId}`);
                const status = meta?.status ?? "valid";
                const accent = resolveAccentStyle(meta?.resolved_color || "blue", isDark);

                if (status === "broken") {
                  return (
                    <span className="mx-0.5 inline-flex items-center gap-1 rounded-[5px] border border-[var(--danger-border)] bg-[var(--danger-bg)] px-1.5 py-0.5 text-[12px] font-medium text-[var(--danger)]">
                      <AlertTriangle className="h-3 w-3" />
                      {children} (Broken)
                    </span>
                  );
                }
                if (status === "restricted") {
                  return (
                    <span className="mx-0.5 inline-flex items-center gap-1 rounded-[5px] border border-[var(--border-subtle)] bg-[var(--bg-muted)] px-1.5 py-0.5 text-[12px] font-medium text-[var(--text-muted)]">
                      <Lock className="h-3 w-3" />
                      Restricted
                    </span>
                  );
                }

                return (
                  <button
                    type="button"
                    onClick={() => {
                      if (targetType === "article") {
                        onNavigateArticle?.(meta?.target_project_id ?? null, targetId);
                      } else {
                        onNavigateSource?.(meta?.target_project_id ?? null, targetId);
                      }
                    }}
                    className="mx-0.5 inline-flex items-center gap-1 rounded-[5px] border px-1.5 py-0.5 text-[12px] font-medium transition-opacity hover:opacity-85"
                    style={{
                      backgroundColor: accent.bg,
                      borderColor: accent.border,
                      color: accent.text,
                    }}
                  >
                    {targetType === "source" ? (
                      <Database className="h-3 w-3" />
                    ) : (
                      <FileText className="h-3 w-3" />
                    )}
                    <span>{meta?.resolved_title || children}</span>
                  </button>
                );
              }
              return (
                <a
                  href={href}
                  target="_blank"
                  rel="noreferrer"
                  className="underline decoration-[var(--border-strong)] underline-offset-2 hover:text-[var(--text-primary)]"
                >
                  {children}
                </a>
              );
            },
          }}
        >
          {preprocessedMarkdown}
        </ReactMarkdown>

        {/* Automatic Footnotes Section */}
        {liveFootnotes.length > 0 ? (
          <section className="mt-8 border-t border-[var(--border-subtle)] pt-4">
            <h4 className="mb-2.5 text-[11px] font-bold uppercase tracking-[0.06em] text-[var(--text-muted)]">
              Footnotes ({liveFootnotes.length})
            </h4>
            <ol className="space-y-1.5 pl-0 text-[12px] text-[var(--text-secondary)]">
              {liveFootnotes.map((fn) => (
                <li
                  key={fn.key}
                  id={`fn-${fn.key}`}
                  className="flex items-start justify-between gap-2 rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3 py-2"
                >
                  <div className="min-w-0">
                    <span className="mr-1.5 font-mono text-[11px] font-semibold text-[var(--text-primary)]">
                      [^{fn.key}]
                    </span>
                    <span className="break-words">
                      {fn.rawText.replace(WIKILINK_RE, (_f, _t, _id, lbl) => lbl || "Source")}
                    </span>
                  </div>
                  {fn.sourceId && onNavigateSource ? (
                    <button
                      type="button"
                      onClick={() => onNavigateSource(null, fn.sourceId!)}
                      className="shrink-0 rounded border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-2 py-0.5 text-[11px] font-medium text-[var(--text-primary)] hover:bg-[var(--bg-muted)]"
                    >
                      Open Source
                    </button>
                  ) : null}
                </li>
              ))}
            </ol>
          </section>
        ) : null}
      </div>
    </div>
  );
}
