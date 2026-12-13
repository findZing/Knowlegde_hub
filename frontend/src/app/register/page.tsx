/**
 * Monochrome Create Account page (`/register`).
 */

"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Layers, Moon, Sun } from "lucide-react";
import { useApp } from "@/context/app-context";
import { authApi } from "@/services/api";
import { ErrorBanner } from "@/components/ui/states";

/**
 * Registration page component.
 */
export default function RegisterPage() {
  const router = useRouter();
  const { user, handleAuthSuccess, isDark, toggleTheme, locale, toggleLocale, theme } = useApp();
  const [displayName, setDisplayName] = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (user) router.replace("/");
  }, [user, router]);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const session = await authApi.register({
        display_name: displayName.trim(),
        username: username.trim().toLowerCase(),
        email: email.trim(),
        password,
        locale,
        theme,
      });
      handleAuthSuccess(session);
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed.");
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

      <div className="w-full max-w-[420px] rounded-[12px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] p-7 shadow-sm">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-[10px] bg-[var(--primary-bg)] text-[var(--primary-fg)]">
            <Layers className="h-5 w-5" />
          </div>
          <h1 className="text-[22px] font-bold tracking-tight">
            {locale === "vi" ? "Tạo tài khoản mới" : "Create your account"}
          </h1>
          <p className="mt-1 text-[13px] text-[var(--text-secondary)]">
            {locale === "vi"
              ? "Xây dựng kho tri thức, liên kết bài viết và kết nối AI Agent qua MCP"
              : "Build projects, synthesize Markdown articles, and connect AI Agents via MCP"}
          </p>
        </div>

        {error ? (
          <div className="mb-4">
            <ErrorBanner message={error} />
          </div>
        ) : null}

        <form onSubmit={onSubmit} className="space-y-3.5">
          <div>
            <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
              {locale === "vi" ? "Tên hiển thị" : "Display name"}
            </label>
            <input
              type="text"
              required
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="Alex Rivera"
              className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px] focus:outline-none focus:ring-1 focus:ring-[var(--text-primary)]"
            />
          </div>
          <div>
            <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
              Username
            </label>
            <input
              type="text"
              required
              pattern="[a-zA-Z0-9_.-]{3,50}"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="alex_rivera"
              className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px] focus:outline-none focus:ring-1 focus:ring-[var(--text-primary)]"
            />
          </div>
          <div>
            <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
              Email
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="alex@example.com"
              className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px] focus:outline-none focus:ring-1 focus:ring-[var(--text-primary)]"
            />
          </div>
          <div>
            <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
              {locale === "vi" ? "Mật khẩu (tối thiểu 8 ký tự)" : "Password (min 8 characters)"}
            </label>
            <input
              type="password"
              required
              minLength={8}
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
                ? "Đang tạo tài khoản..."
                : "Creating account..."
              : locale === "vi"
                ? "Đăng ký"
                : "Create account"}
          </button>
        </form>

        <p className="mt-5 text-center text-[12px] text-[var(--text-secondary)]">
          {locale === "vi" ? "Đã có tài khoản? " : "Already have an account? "}
          <Link href="/login" className="font-semibold text-[var(--text-primary)] underline">
            {locale === "vi" ? "Đăng nhập" : "Sign in"}
          </Link>
        </p>
      </div>
    </div>
  );
}
