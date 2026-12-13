/**
 * Date, file size, and domain formatting utilities.
 */

import type { Locale } from "@/lib/i18n";

/**
 * Format an ISO timestamp into a concise localized date-time string.
 *
 * @param iso - ISO-8601 date string or null/undefined.
 * @param locale - Active UI locale (`'en'` | `'vi'`).
 * @param dateOnly - When true, omit hours/minutes.
 * @returns Formatted date string or `'—'` when absent.
 */
export function formatDateTime(
  iso: string | null | undefined,
  locale: Locale = "en",
  dateOnly = false,
): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return new Intl.DateTimeFormat(locale === "vi" ? "vi-VN" : "en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
    ...(dateOnly ? {} : { hour: "2-digit", minute: "2-digit" }),
  }).format(d);
}

/**
 * Format a byte size into human-readable units (B, KB, MB, GB).
 *
 * @param bytes - Byte count or null/undefined.
 * @returns Formatted file size string.
 */
export function formatBytes(bytes: number | null | undefined): string {
  if (bytes == null || bytes < 0) return "—";
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB"];
  let val = bytes / 1024;
  let idx = 0;
  while (val >= 1024 && idx < units.length - 1) {
    val /= 1024;
    idx += 1;
  }
  return `${val.toFixed(val >= 10 ? 0 : 1)} ${units[idx]}`;
}

/**
 * Extract the clean hostname from a URL string.
 *
 * @param url - Raw URL string.
 * @returns Hostname without leading `www.`, or original string on parse failure.
 */
export function extractDomain(url: string | null | undefined): string {
  if (!url) return "";
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}
