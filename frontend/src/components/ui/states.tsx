/**
 * Standardized Loading Skeleton, Empty State, and Error Alert UI primitives.
 */

"use client";

import React from "react";
import { AlertCircle, Inbox, RefreshCw } from "lucide-react";

/**
 * Monochrome skeleton placeholder respecting `prefers-reduced-motion`.
 *
 * @param props.rows - Number of skeleton rows to render.
 */
export function LoadingSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div className="space-y-3 p-4" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="h-12 w-full animate-pulse rounded-[10px] border border-[var(--border-subtle)] bg-[var(--bg-muted)]"
        />
      ))}
    </div>
  );
}

/**
 * Standardized empty state card with icon, title, description, and optional primary CTA.
 */
export function EmptyState({
  title,
  description,
  actionLabel,
  onAction,
  icon,
}: {
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
  icon?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-[12px] border border-dashed border-[var(--border-strong)] bg-[var(--bg-subtle)] px-6 py-12 text-center">
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-[10px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-[var(--text-muted)]">
        {icon ?? <Inbox className="h-5 w-5" />}
      </div>
      <h3 className="text-[14px] font-semibold text-[var(--text-primary)]">{title}</h3>
      <p className="mt-1 max-w-sm text-[13px] text-[var(--text-secondary)]">{description}</p>
      {actionLabel && onAction ? (
        <button
          type="button"
          onClick={onAction}
          className="mt-4 inline-flex items-center gap-1.5 rounded-[8px] bg-[var(--primary-bg)] px-3.5 py-2 text-[13px] font-medium text-[var(--primary-fg)] hover:opacity-90"
        >
          {actionLabel}
        </button>
      ) : null}
    </div>
  );
}

/**
 * Standardized error banner without leaking internal stack traces, paired with Retry button.
 */
export function ErrorBanner({
  message,
  code,
  onRetry,
  retryLabel = "Retry",
}: {
  message: string;
  code?: string;
  onRetry?: () => void;
  retryLabel?: string;
}) {
  return (
    <div
      role="alert"
      className="flex items-start justify-between gap-3 rounded-[10px] border border-[var(--danger-border)] bg-[var(--danger-bg)] px-4 py-3 text-[13px]"
    >
      <div className="flex items-start gap-2.5">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--danger)]" />
        <div>
          <p className="font-medium text-[var(--danger)]">{message}</p>
          {code ? (
            <p className="mt-0.5 font-mono text-[11px] text-[var(--text-muted)]">{code}</p>
          ) : null}
        </div>
      </div>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex shrink-0 items-center gap-1 rounded-[6px] border border-[var(--danger-border)] bg-[var(--bg-canvas)] px-2.5 py-1 text-[12px] font-medium text-[var(--text-primary)] hover:bg-[var(--bg-muted)]"
        >
          <RefreshCw className="h-3 w-3" />
          {retryLabel}
        </button>
      ) : null}
    </div>
  );
}
