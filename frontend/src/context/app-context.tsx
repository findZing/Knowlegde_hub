/**
 * Global Application Context: Auth session, Light/Dark theme, EN/VI locale,
 * Browser-style open Project Tabs, SSE indicator, and Cmd+K Command Palette state.
 */

"use client";

import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { clearAuthTokens, getAccessToken, getRefreshToken, setAuthTokens } from "@/lib/api-client";
import type { Locale } from "@/lib/i18n";
import { authApi, healthApi } from "@/services/api";
import type { SseStatus } from "@/hooks/use-project-sse";
import type { AuthSessionResponse, Project, RuntimeLimits, UserProfile } from "@/types/api";

export interface OpenProjectTab {
  id: string;
  name: string;
  color: string;
}

interface AppContextValue {
  user: UserProfile | null;
  authLoading: boolean;
  theme: "light" | "dark";
  isDark: boolean;
  locale: Locale;
  sseStatus: SseStatus;
  runtimeLimits: RuntimeLimits | null;
  openTabs: OpenProjectTab[];
  commandOpen: boolean;
  setCommandOpen: (open: boolean) => void;
  setSseStatus: (status: SseStatus) => void;
  toggleTheme: () => void;
  setTheme: (theme: "light" | "dark") => void;
  toggleLocale: () => void;
  setLocale: (locale: Locale) => void;
  handleAuthSuccess: (session: AuthSessionResponse) => void;
  refreshUser: () => Promise<void>;
  logout: () => Promise<void>;
  openProjectTab: (project: Pick<Project, "id" | "name" | "color">) => void;
  closeProjectTab: (projectId: string) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

const THEME_STORAGE_KEY = "kh_theme_v1";
const LOCALE_STORAGE_KEY = "kh_locale_v1";
const TABS_STORAGE_KEY = "kh_open_tabs_v1";

/**
 * Top-level client provider wrapping the Knowledge Hub application.
 *
 * @param props.children - Nested route tree.
 * @returns Context provider element.
 */
export function AppProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [theme, setThemeState] = useState<"light" | "dark">("light");
  const [locale, setLocaleState] = useState<Locale>("vi");
  const [sseStatus, setSseStatus] = useState<SseStatus>("idle");
  const [runtimeLimits, setRuntimeLimits] = useState<RuntimeLimits | null>(null);
  const [openTabs, setOpenTabs] = useState<OpenProjectTab[]>([]);
  const [commandOpen, setCommandOpen] = useState(false);

  const applyThemeClass = useCallback((nextTheme: "light" | "dark") => {
    if (typeof document === "undefined") return;
    document.documentElement.classList.toggle("dark", nextTheme === "dark");
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, nextTheme);
    } catch {
      // Ignore storage error.
    }
  }, []);

  const setTheme = useCallback(
    (nextTheme: "light" | "dark") => {
      setThemeState(nextTheme);
      applyThemeClass(nextTheme);
    },
    [applyThemeClass],
  );

  const toggleTheme = useCallback(() => {
    setThemeState((prev) => {
      const next = prev === "dark" ? "light" : "dark";
      applyThemeClass(next);
      return next;
    });
  }, [applyThemeClass]);

  const setLocale = useCallback((nextLocale: Locale) => {
    setLocaleState(nextLocale);
    try {
      window.localStorage.setItem(LOCALE_STORAGE_KEY, nextLocale);
    } catch {
      // Ignore storage error.
    }
  }, []);

  const toggleLocale = useCallback(() => {
    setLocaleState((prev) => {
      const next: Locale = prev === "en" ? "vi" : "en";
      try {
        window.localStorage.setItem(LOCALE_STORAGE_KEY, next);
      } catch {
        // Ignore storage error.
      }
      return next;
    });
  }, []);

  const refreshUser = useCallback(async () => {
    const token = getAccessToken();
    if (!token) {
      setUser(null);
      setAuthLoading(false);
      return;
    }
    try {
      const me = await authApi.getMe();
      setUser(me);
    } catch {
      clearAuthTokens();
      setUser(null);
    } finally {
      setAuthLoading(false);
    }
  }, []);

  useEffect(() => {
    try {
      const savedTheme = window.localStorage.getItem(THEME_STORAGE_KEY);
      if (savedTheme === "dark" || savedTheme === "light") {
        setThemeState(savedTheme);
        applyThemeClass(savedTheme);
      }
      const savedLocale = window.localStorage.getItem(LOCALE_STORAGE_KEY);
      if (savedLocale === "en" || savedLocale === "vi") {
        setLocaleState(savedLocale);
      }
      const savedTabs = window.localStorage.getItem(TABS_STORAGE_KEY);
      if (savedTabs) {
        const parsed = JSON.parse(savedTabs) as OpenProjectTab[];
        if (Array.isArray(parsed)) setOpenTabs(parsed.slice(0, 8));
      }
    } catch {
      // Ignore storage parsing errors.
    }
    void refreshUser();
    healthApi
      .get()
      .then((h) => {
        if (h.limits) setRuntimeLimits(h.limits);
      })
      .catch(() => {
        // Backend may be offline during initial render; limits remain null until reachable.
      });
  }, [applyThemeClass, refreshUser]);

  // Global Cmd+K / Ctrl+K shortcut
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCommandOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const persistTabs = useCallback((tabs: OpenProjectTab[]) => {
    try {
      window.localStorage.setItem(TABS_STORAGE_KEY, JSON.stringify(tabs));
    } catch {
      // Ignore storage errors.
    }
  }, []);

  const openProjectTab = useCallback(
    (project: Pick<Project, "id" | "name" | "color">) => {
      setOpenTabs((prev) => {
        const exists = prev.find((tab) => tab.id === project.id);
        let next: OpenProjectTab[];
        if (exists) {
          next = prev.map((tab) =>
            tab.id === project.id
              ? { id: project.id, name: project.name, color: project.color }
              : tab,
          );
        } else {
          next = [...prev, { id: project.id, name: project.name, color: project.color }].slice(-8);
        }
        persistTabs(next);
        return next;
      });
    },
    [persistTabs],
  );

  const closeProjectTab = useCallback(
    (projectId: string) => {
      setOpenTabs((prev) => {
        const next = prev.filter((tab) => tab.id !== projectId);
        persistTabs(next);
        return next;
      });
    },
    [persistTabs],
  );

  const handleAuthSuccess = useCallback(
    (session: AuthSessionResponse) => {
      setAuthTokens(session.access_token, session.refresh_token);
      setUser(session.user);
      setAuthLoading(false);
      if (session.user.theme === "dark" || session.user.theme === "light") {
        setTheme(session.user.theme);
      }
      if (session.user.locale === "en" || session.user.locale === "vi") {
        setLocale(session.user.locale);
      }
    },
    [setLocale, setTheme],
  );

  const logout = useCallback(async () => {
    const rt = getRefreshToken();
    try {
      if (rt) await authApi.logout(rt);
    } catch {
      // Always clear local session even if server logout fails.
    } finally {
      clearAuthTokens();
      setUser(null);
      setOpenTabs([]);
      persistTabs([]);
    }
  }, [persistTabs]);

  const value = useMemo<AppContextValue>(
    () => ({
      user,
      authLoading,
      theme,
      isDark: theme === "dark",
      locale,
      sseStatus,
      runtimeLimits,
      openTabs,
      commandOpen,
      setCommandOpen,
      setSseStatus,
      toggleTheme,
      setTheme,
      toggleLocale,
      setLocale,
      handleAuthSuccess,
      refreshUser,
      logout,
      openProjectTab,
      closeProjectTab,
    }),
    [
      user,
      authLoading,
      theme,
      locale,
      sseStatus,
      runtimeLimits,
      openTabs,
      commandOpen,
      toggleTheme,
      setTheme,
      toggleLocale,
      setLocale,
      handleAuthSuccess,
      refreshUser,
      logout,
      openProjectTab,
      closeProjectTab,
    ],
  );

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

/**
 * Consume global Knowledge Hub context.
 *
 * @returns AppContextValue.
 */
export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error("useApp must be used inside AppProvider");
  }
  return ctx;
}
