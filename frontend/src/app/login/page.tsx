/**
 * Monochrome Sign In page (`/login`) with Email/Username + Password and optional Google OAuth.
 */

"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Layers, Moon, Sun } from "lucide-react";
import { useApp } from "@/context/app-context";
import { getApiBaseUrl } from "@/lib/env";
import { authApi, healthApi } from "@/services/api";
import { ErrorBanner } from "@/components/ui/states";

/**
 * Login page component.
 */
export default function LoginPage() {
  const router = useRouter();
  const { user, handleAuthSuccess, isDark, toggleTheme, locale, toggleLocale } = useApp();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [googleEnabled, setGoogleEnabled] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (user) router.replace("/");
  }, [user, router]);

  useEffect(() => {
    healthApi
      .get()
      .then((h) => setGoogleEnabled(Boolean(h.features?.google_oauth_enabled)))
      .catch(() => setGoogleEnabled(false));
  }, []);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const session = await authApi.login({
        username_or_email: identifier.trim(),
        password,
      });
      handleAuthSuccess(session);
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid credentials.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex h-full min-h-screen flex-col items-center justify-center bg-[var(--bg-subtle)] px-4">
      <div className="fixed right-4 top-4 flex items-center gap-1.5">
        <button
          type="button"
          onClick={toggleLocale}
          className="rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2.5 py-1 font-mono text-[11px] font-medium"
        >
          {locale.toUpperCase()}
        </button>
        <button
          type="button"
          onClick={toggleTheme}
          className="inline-flex h-7 w-7 items-center justify-center rounded-[7px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)]"
        >
          {isDark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
        </button>
      </div>

      <div className="w-full max-w-[400px] rounded-[12px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] p-7 shadow-sm">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-[10px] bg-[var(--primary-bg)] text-[var(--primary-fg)]">
            <Layers className="h-5 w-5" />
          </div>
          <h1 className="text-[22px] font-bold tracking-tight">Knowledge Hub</h1>
          <p className="mt-1 text-[13px] text-[var(--text-secondary)]">
            {locale === "vi"
              ? "Đăng nhập vào kho tri thức & không gian làm việc MCP"
              : "Sign in to your knowledge base & MCP workspace"}
          </p>
        </div>

        {googleEnabled ? (
          <>
            <a
              href={`${getApiBaseUrl()}/auth/google/start`}
              className="flex w-full items-center justify-center gap-2 rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-4 py-2 text-[13px] font-medium hover:bg-[var(--bg-muted)]"
            >
              Continue with Google
            </a>
            <div className="my-4 flex items-center gap-3 text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
              <div className="h-px flex-1 bg-[var(--border-subtle)]" />
              <span>{locale === "vi" ? "hoặc" : "or"}</span>
              <div className="h-px flex-1 bg-[var(--border-subtle)]" />
            </div>
          </>
        ) : null}

        {error ? (
          <div className="mb-4">
            <ErrorBanner message={error} />
          </div>
        ) : null}

        <form onSubmit={onSubmit} className="space-y-3.5">
          <div>
            <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
              {locale === "vi" ? "Email hoặc Username" : "Email or Username"}
            </label>
            <input
              type="text"
              required
              autoComplete="username"
              value={identifier}
              onChange={(e) => setIdentifier(e.target.value)}
              placeholder="name@example.com"
              className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px] focus:outline-none focus:ring-1 focus:ring-[var(--text-primary)]"
            />
          </div>
          <div>
            <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
              {locale === "vi" ? "Mật khẩu" : "Password"}
            </label>
            <input
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px] focus:outline-none focus:ring-1 focus:ring-[var(--text-primary)]"
            />
          </div>
          <button
            type="submit"
            disabled={submitting}
            className="mt-2 w-full rounded-[8px] bg-[var(--primary-bg)] py-2 text-[13px] font-semibold text-[var(--primary-fg)] hover:opacity-90 disabled:opacity-50"
          >
            {submitting
              ? locale === "vi"
                ? "Đang đăng nhập..."
                : "Signing in..."
              : locale === "vi"
                ? "Đăng nhập"
                : "Sign in"}
          </button>
        </form>

        <p className="mt-5 text-center text-[12px] text-[var(--text-secondary)]">
          {locale === "vi" ? "Chưa có tài khoản? " : "New to Knowledge Hub? "}
          <Link href="/register" className="font-semibold text-[var(--text-primary)] underline">
            {locale === "vi" ? "Tạo tài khoản" : "Create account"}
          </Link>
        </p>
      </div>
    </div>
  );
}
