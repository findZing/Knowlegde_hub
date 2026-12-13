/**
 * Planx-inspired Global Top Browser-Tab Bar with Home, Open Project Tabs,
 * Cmd+K trigger, SSE Realtime indicator, EN/VI locale switch, Light/Dark toggle, and User menu.
 */

"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Home,
  KeyRound,
  LogOut,
  Moon,
  Plus,
  Search,
  Settings,
  Sun,
  X,
} from "lucide-react";
import { useApp } from "@/context/app-context";
import { resolveAccentStyle } from "@/lib/colors";
import { t } from "@/lib/i18n";

/**
 * Persistent top browser-style bar visible on authenticated routes.
 */
export function TopBar() {
  const pathname = usePathname();
  const router = useRouter();
  const {
    user,
    isDark,
    locale,
    sseStatus,
    openTabs,
    setCommandOpen,
    toggleTheme,
    toggleLocale,
    closeProjectTab,
    logout,
  } = useApp();

  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!menuOpen) return;
    const onDown = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    };
    window.addEventListener("mousedown", onDown);
    return () => window.removeEventListener("mousedown", onDown);
  }, [menuOpen]);

  // Hide top bar on auth pages
  if (pathname === "/login" || pathname === "/register") {
    return null;
  }

  const isHome = pathname === "/";

  const handleCloseTab = (e: React.MouseEvent, tabId: string) => {
    e.preventDefault();
    e.stopPropagation();
    closeProjectTab(tabId);
    if (pathname.startsWith(`/projects/${tabId}`)) {
      router.push("/");
    }
  };

  return (
    <header className="flex h-11 shrink-0 items-center justify-between border-b border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-2.5 text-[12px] select-none">
      {/* Left: Browser-style Home & Open Project Tabs */}
      <div className="flex min-w-0 flex-1 items-center gap-1 overflow-x-auto pr-2">
        <Link
          href="/"
          className={`inline-flex shrink-0 items-center gap-1.5 rounded-[7px] px-2.5 py-1.5 font-medium transition-colors ${
            isHome
              ? "bg-[var(--bg-canvas)] text-[var(--text-primary)] shadow-xs ring-1 ring-[var(--border-subtle)]"
              : "text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
          }`}
        >
          <Home className="h-3.5 w-3.5" />
          <span>{t(locale, "home")}</span>
        </Link>

        {openTabs.map((tab) => {
          const active = pathname.startsWith(`/projects/${tab.id}`);
          const accent = resolveAccentStyle(tab.color, isDark);
          return (
            <Link
              key={tab.id}
              href={`/projects/${tab.id}`}
              className={`group inline-flex max-w-[190px] shrink-0 items-center gap-1.5 rounded-[7px] px-2.5 py-1.5 transition-colors ${
                active
                  ? "bg-[var(--bg-canvas)] font-medium text-[var(--text-primary)] shadow-xs ring-1 ring-[var(--border-subtle)]"
                  : "text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
              }`}
            >
              <span
                className="h-2 w-2 shrink-0 rounded-full"
                style={{ backgroundColor: accent.dot }}
              />
              <span className="truncate">{tab.name}</span>
              <button
                type="button"
                aria-label={`Close ${tab.name}`}
                onClick={(e) => handleCloseTab(e, tab.id)}
                className="ml-0.5 rounded p-0.5 text-[var(--text-muted)] opacity-60 hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)] group-hover:opacity-100"
              >
                <X className="h-3 w-3" />
              </button>
            </Link>
          );
        })}

        <Link
          href="/?new=1"
          title={t(locale, "newProject")}
          className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-[7px] text-[var(--text-muted)] hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
        >
          <Plus className="h-3.5 w-3.5" />
        </Link>
      </div>

      {/* Right: Cmd+K, SSE Indicator, Locale, Theme, User Menu */}
      <div className="flex shrink-0 items-center gap-1.5">
        {user ? (
          <button
            type="button"
            onClick={() => setCommandOpen(true)}
            className="hidden items-center gap-2 rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2.5 py-1 text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)] sm:inline-flex"
          >
            <Search className="h-3.5 w-3.5" />
            <span className="text-[12px]">{t(locale, "searchPlaceholder")}</span>
            <kbd className="rounded border border-[var(--border-subtle)] bg-[var(--bg-muted)] px-1 font-mono text-[10px] text-[var(--text-muted)]">
              ⌘K
            </kbd>
          </button>
        ) : null}

        {pathname.startsWith("/projects/") ? (
          <span
            className="hidden items-center gap-1.5 rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1 text-[11px] text-[var(--text-secondary)] md:inline-flex"
            title="Realtime SSE Synchronization"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                sseStatus === "connected"
                  ? "bg-emerald-500"
                  : sseStatus === "reconnecting"
                    ? "animate-pulse bg-amber-500"
                    : "bg-zinc-400"
              }`}
            />
            <span>
              {sseStatus === "connected"
                ? t(locale, "sseSynced")
                : sseStatus === "reconnecting"
                  ? t(locale, "sseReconnecting")
                  : t(locale, "sseOffline")}
            </span>
          </span>
        ) : null}

        <button
          type="button"
          onClick={toggleLocale}
          title="Switch language EN / VI"
          className="rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1 font-mono text-[11px] font-medium text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
        >
          {locale.toUpperCase()}
        </button>

        <button
          type="button"
          onClick={toggleTheme}
          title={isDark ? "Switch to Light Mode" : "Switch to Dark Mode"}
          aria-label="Toggle Theme"
          className="inline-flex h-7 w-7 items-center justify-center rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
        >
          {isDark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
        </button>

        {user ? (
          <div className="relative" ref={menuRef}>
            <button
              type="button"
              onClick={() => setMenuOpen((o) => !o)}
              className="inline-flex items-center gap-1.5 rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1 text-[12px] font-medium text-[var(--text-primary)] hover:border-[var(--border-strong)]"
            >
              <span className="flex h-4 w-4 items-center justify-center rounded-full bg-[var(--primary-bg)] text-[10px] font-bold text-[var(--primary-fg)]">
                {user.display_name.slice(0, 1).toUpperCase()}
              </span>
              <span className="hidden max-w-[110px] truncate sm:inline">{user.display_name}</span>
            </button>

            {menuOpen ? (
              <div className="absolute right-0 top-9 z-50 w-52 rounded-[10px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] p-1.5 shadow-xl">
                <div className="border-b border-[var(--border-subtle)] px-2.5 py-2">
                  <p className="truncate text-[12px] font-semibold text-[var(--text-primary)]">
                    {user.display_name}
                  </p>
                  <p className="truncate text-[11px] text-[var(--text-muted)]">@{user.username}</p>
                </div>
                <Link
                  href="/settings"
                  onClick={() => setMenuOpen(false)}
                  className="mt-1 flex items-center gap-2 rounded-[7px] px-2.5 py-1.5 text-[12px] text-[var(--text-primary)] hover:bg-[var(--bg-muted)]"
                >
                  <Settings className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                  {t(locale, "settings")}
                </Link>
                <Link
                  href="/settings?tab=mcp"
                  onClick={() => setMenuOpen(false)}
                  className="flex items-center gap-2 rounded-[7px] px-2.5 py-1.5 text-[12px] text-[var(--text-primary)] hover:bg-[var(--bg-muted)]"
                >
                  <KeyRound className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                  MCP Tokens
                </Link>
                <button
                  type="button"
                  onClick={async () => {
                    setMenuOpen(false);
                    await logout();
                    router.push("/login");
                  }}
                  className="mt-1 flex w-full items-center gap-2 rounded-[7px] border-t border-[var(--border-subtle)] px-2.5 py-1.5 pt-2 text-[12px] text-[var(--danger)] hover:bg-[var(--danger-bg)]"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  {t(locale, "signOut")}
                </button>
              </div>
            ) : null}
          </div>
        ) : null}
      </div>
    </header>
  );
}
