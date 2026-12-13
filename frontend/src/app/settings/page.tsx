/**
 * Settings Page (`/settings`):
 * 1. MCP Access Tokens (generate once + copyable `mcpServers` JSON snippet + revoke)
 * 2. AI Agent Bots (create/edit/toggle/delete dedicated Agent identities)
 * 3. Profile & Security (display name, locale, theme, password change)
 */

"use client";

import React, { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Bot, Check, Copy, KeyRound, Plus, Shield, Trash2, User } from "lucide-react";
import { useApp } from "@/context/app-context";
import { resolveAccentStyle } from "@/lib/colors";
import { getMcpServerUrl } from "@/lib/env";
import { formatDateTime } from "@/lib/format";
import { AuthGuard } from "@/components/shell/auth-guard";
import { ColorPicker } from "@/components/ui/color-picker";
import { ErrorBanner, LoadingSkeleton } from "@/components/ui/states";
import { authApi, projectsApi } from "@/services/api";
import type { AgentBot, MCPToken, MCPTokenCreated, Project } from "@/types/api";

type SettingsTab = "mcp" | "bots" | "profile";

function SettingsContent() {
  const searchParams = useSearchParams();
  const { user, isDark, locale, runtimeLimits, setLocale, setTheme, refreshUser } = useApp();

  const initialTab = (searchParams.get("tab") as SettingsTab) || "mcp";
  const [tab, setTab] = useState<SettingsTab>(
    ["mcp", "bots", "profile"].includes(initialTab) ? initialTab : "mcp",
  );

  const [tokens, setTokens] = useState<MCPToken[]>([]);
  const [bots, setBots] = useState<AgentBot[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // MCP Token generation state
  const [newTokenBanner, setNewTokenBanner] = useState<MCPTokenCreated | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [tokName, setTokName] = useState("");
  const [actingMode, setActingMode] = useState<"self" | "bot">("self");
  const [actingBotId, setActingBotId] = useState("");
  const [scopeRead, setScopeRead] = useState(true);
  const [scopeWrite, setScopeWrite] = useState(true);
  const [projectScopeMode, setProjectScopeMode] = useState<"all" | "selected">("all");
  const [selectedProjectIds, setSelectedProjectIds] = useState<string[]>([]);
  const [expiresDays, setExpiresDays] = useState<string>("");
  const initializedExpiresRef = useRef(false);

  // Bot creation state
  const [botHandle, setBotHandle] = useState("");
  const [botName, setBotName] = useState("");
  const [botDesc, setBotDesc] = useState("");
  const [botColor, setBotColor] = useState("violet");

  // Profile state
  const [displayName, setDisplayName] = useState(user?.display_name || "");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [tList, bList, pList] = await Promise.all([
        authApi.listMcpTokens(),
        authApi.listBots(),
        projectsApi.list({ filter: "all" }),
      ]);
      setTokens(tList);
      setBots(bList);
      setProjects(pList);
      if (bList.length > 0 && !actingBotId) setActingBotId(bList[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load settings.");
    } finally {
      setLoading(false);
    }
  }, [actingBotId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (!initializedExpiresRef.current && runtimeLimits?.mcp_default_token_expire_days) {
      initializedExpiresRef.current = true;
      setExpiresDays(String(runtimeLimits.mcp_default_token_expire_days));
    }
  }, [runtimeLimits]);

  useEffect(() => {
    if (user) setDisplayName(user.display_name);
  }, [user]);

  const copyText = async (key: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(null), 1800);
    } catch {
      // Clipboard blocked in non-HTTPS contexts.
    }
  };

  const handleGenerateToken = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const scopes: ("mcp:read" | "mcp:write")[] = [];
    if (scopeRead) scopes.push("mcp:read");
    if (scopeWrite) scopes.push("mcp:write");
    if (scopes.length === 0) {
      setError("Select at least one MCP scope.");
      return;
    }
    try {
      const created = await authApi.createMcpToken({
        name: tokName.trim(),
        acting_self: actingMode === "self",
        acting_bot_id: actingMode === "bot" ? actingBotId : null,
        scopes,
        project_scope_mode: projectScopeMode,
        project_ids: projectScopeMode === "selected" ? selectedProjectIds : [],
        expires_in_days: expiresDays ? Number(expiresDays) : null,
      });
      setNewTokenBanner(created);
      setTokName("");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate token.");
    }
  };

  const handleCreateBot = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await authApi.createBot({
        handle: botHandle.trim().toLowerCase(),
        display_name: botName.trim(),
        description: botDesc.trim() || undefined,
        color: botColor,
      });
      setBotHandle("");
      setBotName("");
      setBotDesc("");
      setNotice(locale === "vi" ? "Đã tạo AI Agent Bot thành công." : "AI Agent Bot created.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create bot.");
    }
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const updated = await authApi.updateMe({
        display_name: displayName.trim(),
        locale,
        theme: isDark ? "dark" : "light",
        current_password: currentPassword || undefined,
        new_password: newPassword || undefined,
      });
      setLocale(updated.locale);
      setTheme(updated.theme);
      setCurrentPassword("");
      setNewPassword("");
      await refreshUser();
      setNotice(locale === "vi" ? "Đã cập nhật hồ sơ." : "Profile updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update profile.");
    }
  };

  return (
    <div className="h-full overflow-y-auto bg-[var(--bg-canvas)] px-8 py-7">
      <div className="mx-auto max-w-4xl space-y-6">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-[0.06em] text-[var(--text-muted)]">
            Workspace & Integration
          </p>
          <h1 className="mt-1 text-[26px] font-bold tracking-[-0.02em]">
            {locale === "vi" ? "Cài đặt & Kết nối MCP" : "Settings & MCP Integration"}
          </h1>
        </div>

        {/* 3 Pill Tabs */}
        <div className="inline-flex rounded-[10px] border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-1 text-[13px]">
          {(
            [
              { key: "mcp", label: "MCP Access Tokens", icon: KeyRound },
              { key: "bots", label: "AI Agent Bots", icon: Bot },
              {
                key: "profile",
                label: locale === "vi" ? "Hồ sơ & Bảo mật" : "Profile & Security",
                icon: User,
              },
            ] as const
          ).map((item) => {
            const Icon = item.icon;
            const active = tab === item.key;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => {
                  setTab(item.key);
                  setNotice(null);
                  setError(null);
                }}
                className={`inline-flex items-center gap-1.5 rounded-[7px] px-3.5 py-1.5 font-medium transition-colors ${
                  active
                    ? "bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {item.label}
              </button>
            );
          })}
        </div>

        {error ? <ErrorBanner message={error} /> : null}
        {notice ? (
          <div className="rounded-[10px] border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-[13px] text-emerald-700 dark:text-emerald-300">
            {notice}
          </div>
        ) : null}

        {loading ? (
          <LoadingSkeleton rows={4} />
        ) : tab === "mcp" ? (
          <div className="space-y-6">
            {/* One-time Raw Token Banner */}
            {newTokenBanner ? (
              <div className="rounded-[12px] border border-zinc-800 bg-zinc-950 p-5 text-zinc-50">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <p className="text-[11px] font-bold uppercase tracking-[0.06em] text-emerald-400">
                      Token Generated — Copy Now (Shown Once)
                    </p>
                    <p className="mt-1 text-[13px] text-zinc-300">
                      {newTokenBanner.name} · Acting as {newTokenBanner.acting_name}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setNewTokenBanner(null)}
                    className="rounded px-2 py-1 text-[12px] text-zinc-400 hover:bg-zinc-800 hover:text-white"
                  >
                    Dismiss
                  </button>
                </div>

                <div className="mt-3 flex items-center gap-2 rounded-[8px] border border-zinc-800 bg-zinc-900 px-3 py-2 font-mono text-[12px]">
                  <span className="flex-1 truncate text-emerald-300">
                    {newTokenBanner.raw_token}
                  </span>
                  <button
                    type="button"
                    onClick={() => copyText("raw", newTokenBanner.raw_token)}
                    className="inline-flex items-center gap-1 rounded bg-zinc-800 px-2.5 py-1 text-[11px] text-white hover:bg-zinc-700"
                  >
                    {copiedKey === "raw" ? (
                      <Check className="h-3.5 w-3.5" />
                    ) : (
                      <Copy className="h-3.5 w-3.5" />
                    )}
                    Copy Token
                  </button>
                </div>

                <div className="mt-4">
                  <div className="mb-1.5 flex items-center justify-between text-[11px] text-zinc-400">
                    <span>MCP Client Config (`mcpServers` — Streamable HTTP `{getMcpServerUrl()}`)</span>
                    <button
                      type="button"
                      onClick={() =>
                        copyText(
                          "snippet",
                          JSON.stringify(newTokenBanner.mcp_config_snippet, null, 2),
                        )
                      }
                      className="inline-flex items-center gap-1 text-zinc-300 hover:text-white"
                    >
                      {copiedKey === "snippet" ? (
                        <Check className="h-3 w-3" />
                      ) : (
                        <Copy className="h-3 w-3" />
                      )}
                      Copy JSON
                    </button>
                  </div>
                  <pre className="overflow-x-auto rounded-[8px] border border-zinc-800 bg-zinc-900 p-3 font-mono text-[11px] text-zinc-200">
                    {JSON.stringify(newTokenBanner.mcp_config_snippet, null, 2)}
                  </pre>
                </div>
              </div>
            ) : null}

            {/* Generate Token Form */}
            <form
              onSubmit={handleGenerateToken}
              className="space-y-4 rounded-[12px] border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-5"
            >
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-[15px] font-semibold">Generate MCP Bearer Token</h2>
                  <p className="text-[12px] text-[var(--text-secondary)]">
                    Endpoint: <code className="font-mono">{getMcpServerUrl()}</code>
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div>
                  <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                    Token name
                  </label>
                  <input
                    type="text"
                    required
                    value={tokName}
                    onChange={(e) => setTokName(e.target.value)}
                    placeholder="Claude Desktop / Antigravity"
                    className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px]"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                    Expires in (days, optional)
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={3650}
                    value={expiresDays}
                    placeholder={
                      runtimeLimits
                        ? String(runtimeLimits.mcp_default_token_expire_days)
                        : undefined
                    }
                    onChange={(e) => setExpiresDays(e.target.value)}
                    className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px]"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div>
                  <label className="mb-1.5 block text-[12px] font-medium text-[var(--text-secondary)]">
                    Acting Identity
                  </label>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => setActingMode("self")}
                      className={`flex-1 rounded-[8px] border px-3 py-1.5 text-[12px] font-medium ${
                        actingMode === "self"
                          ? "border-[var(--text-primary)] bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                          : "border-[var(--border-subtle)] bg-[var(--bg-canvas)]"
                      }`}
                    >
                      My Account
                    </button>
                    <button
                      type="button"
                      onClick={() => setActingMode("bot")}
                      className={`flex-1 rounded-[8px] border px-3 py-1.5 text-[12px] font-medium ${
                        actingMode === "bot"
                          ? "border-[var(--text-primary)] bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                          : "border-[var(--border-subtle)] bg-[var(--bg-canvas)]"
                      }`}
                    >
                      AI Agent Bot
                    </button>
                  </div>
                  {actingMode === "bot" ? (
                    <select
                      value={actingBotId}
                      onChange={(e) => setActingBotId(e.target.value)}
                      className="mt-2 w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-1.5 text-[12px]"
                    >
                      {bots.length === 0 ? (
                        <option value="">Create a Bot in the AI Agent Bots tab first</option>
                      ) : (
                        bots.map((b) => (
                          <option key={b.id} value={b.id}>
                            {b.display_name} (@{b.handle})
                          </option>
                        ))
                      )}
                    </select>
                  ) : null}
                </div>

                <div>
                  <label className="mb-1.5 block text-[12px] font-medium text-[var(--text-secondary)]">
                    Scopes & Project Access
                  </label>
                  <div className="flex items-center gap-4 text-[12px]">
                    <label className="inline-flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        checked={scopeRead}
                        onChange={(e) => setScopeRead(e.target.checked)}
                      />
                      <span className="font-mono">mcp:read</span>
                    </label>
                    <label className="inline-flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        checked={scopeWrite}
                        onChange={(e) => setScopeWrite(e.target.checked)}
                      />
                      <span className="font-mono">mcp:write</span>
                    </label>
                  </div>
                  <div className="mt-2 flex items-center gap-3 text-[12px]">
                    <label className="inline-flex items-center gap-1">
                      <input
                        type="radio"
                        checked={projectScopeMode === "all"}
                        onChange={() => setProjectScopeMode("all")}
                      />
                      All permitted projects
                    </label>
                    <label className="inline-flex items-center gap-1">
                      <input
                        type="radio"
                        checked={projectScopeMode === "selected"}
                        onChange={() => setProjectScopeMode("selected")}
                      />
                      Selected projects
                    </label>
                  </div>
                </div>
              </div>

              {projectScopeMode === "selected" ? (
                <div className="flex flex-wrap gap-2 rounded-[8px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3">
                  {projects.map((p) => {
                    const checked = selectedProjectIds.includes(p.id);
                    return (
                      <label
                        key={p.id}
                        className="inline-flex cursor-pointer items-center gap-1.5 rounded-[6px] border border-[var(--border-subtle)] px-2.5 py-1 text-[12px]"
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(e) =>
                            setSelectedProjectIds((prev) =>
                              e.target.checked ? [...prev, p.id] : prev.filter((id) => id !== p.id),
                            )
                          }
                        />
                        {p.name}
                      </label>
                    );
                  })}
                </div>
              ) : null}

              <button
                type="submit"
                disabled={actingMode === "bot" && !actingBotId}
                className="inline-flex items-center gap-1.5 rounded-[8px] bg-[var(--primary-bg)] px-4 py-2 text-[13px] font-semibold text-[var(--primary-fg)] hover:opacity-90 disabled:opacity-50"
              >
                <Plus className="h-4 w-4" />
                Generate Token
              </button>
            </form>

            {/* Active Tokens List */}
            <div className="rounded-[12px] border border-[var(--border-subtle)]">
              <div className="border-b border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-4 py-2.5 text-[11px] font-bold uppercase tracking-[0.06em] text-[var(--text-muted)]">
                Active Tokens ({tokens.length})
              </div>
              {tokens.length === 0 ? (
                <p className="px-4 py-8 text-center text-[13px] text-[var(--text-muted)]">
                  No MCP tokens created yet.
                </p>
              ) : (
                <div className="divide-y divide-[var(--border-subtle)]">
                  {tokens.map((tok) => (
                    <div
                      key={tok.id}
                      className="flex flex-wrap items-center justify-between gap-3 px-4 py-3"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="text-[13px] font-semibold">{tok.name}</span>
                          <span className="rounded bg-[var(--bg-muted)] px-1.5 py-0.5 font-mono text-[11px]">
                            {tok.token_prefix}…
                          </span>
                          {tok.revoked_at ? (
                            <span className="rounded bg-[var(--danger-bg)] px-1.5 py-0.5 text-[10px] font-medium text-[var(--danger)]">
                              Revoked
                            </span>
                          ) : null}
                        </div>
                        <p className="mt-0.5 text-[11px] text-[var(--text-secondary)]">
                          Acting as <strong>{tok.acting_name}</strong> · Scopes:{" "}
                          <code className="font-mono">{tok.scopes.join(", ")}</code> · Scope:{" "}
                          {tok.project_scope_mode} · Last used:{" "}
                          {formatDateTime(tok.last_used_at, locale)}
                        </p>
                      </div>
                      {!tok.revoked_at ? (
                        <button
                          type="button"
                          onClick={async () => {
                            await authApi.revokeMcpToken(tok.id);
                            await loadAll();
                          }}
                          className="rounded-[7px] border border-[var(--danger-border)] px-3 py-1 text-[12px] font-medium text-[var(--danger)] hover:bg-[var(--danger-bg)]"
                        >
                          Revoke
                        </button>
                      ) : null}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        ) : tab === "bots" ? (
          <div className="space-y-6">
            <form
              onSubmit={handleCreateBot}
              className="space-y-4 rounded-[12px] border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-5"
            >
              <h2 className="text-[15px] font-semibold">Create AI Agent Bot Identity</h2>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div>
                  <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                    Handle (e.g. research_bot)
                  </label>
                  <input
                    type="text"
                    required
                    value={botHandle}
                    onChange={(e) => setBotHandle(e.target.value)}
                    placeholder="research_bot"
                    className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px]"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                    Display name
                  </label>
                  <input
                    type="text"
                    required
                    value={botName}
                    onChange={(e) => setBotName(e.target.value)}
                    placeholder="Research Synthesizer"
                    className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px]"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                  Description
                </label>
                <input
                  type="text"
                  value={botDesc}
                  onChange={(e) => setBotDesc(e.target.value)}
                  placeholder="Crawls references, summarizes papers, and links articles via MCP."
                  className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px]"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-[12px] font-medium text-[var(--text-secondary)]">
                  Badge color
                </label>
                <ColorPicker value={botColor} onChange={setBotColor} />
              </div>
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 rounded-[8px] bg-[var(--primary-bg)] px-4 py-2 text-[13px] font-semibold text-[var(--primary-fg)] hover:opacity-90"
              >
                <Bot className="h-4 w-4" />
                Create Bot
              </button>
            </form>

            <div className="divide-y divide-[var(--border-subtle)] rounded-[12px] border border-[var(--border-subtle)]">
              {bots.length === 0 ? (
                <p className="px-4 py-8 text-center text-[13px] text-[var(--text-muted)]">
                  No AI Agent Bots created yet.
                </p>
              ) : (
                bots.map((bot) => {
                  const accent = resolveAccentStyle(bot.color, isDark);
                  return (
                    <div
                      key={bot.id}
                      className="flex items-center justify-between gap-4 px-4 py-3"
                    >
                      <div className="flex items-center gap-3">
                        <span
                          className="flex h-8 w-8 items-center justify-center rounded-[8px] border"
                          style={{
                            backgroundColor: accent.bg,
                            borderColor: accent.border,
                            color: accent.text,
                          }}
                        >
                          <Bot className="h-4 w-4" />
                        </span>
                        <div>
                          <p className="text-[13px] font-semibold">
                            {bot.display_name}{" "}
                            <span className="font-mono text-[11px] font-normal text-[var(--text-muted)]">
                              @{bot.handle}
                            </span>
                          </p>
                          <p className="text-[12px] text-[var(--text-secondary)]">
                            {bot.description || "AI Agent Bot"}
                          </p>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={async () => {
                          await authApi.deleteBot(bot.id);
                          await loadAll();
                        }}
                        className="rounded p-1.5 text-[var(--text-muted)] hover:bg-[var(--danger-bg)] hover:text-[var(--danger)]"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  );
                })
              )}
            </div>
          </div>
        ) : (
          <form
            onSubmit={handleSaveProfile}
            className="space-y-4 rounded-[12px] border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-5"
          >
            <h2 className="flex items-center gap-2 text-[15px] font-semibold">
              <Shield className="h-4 w-4" />
              {locale === "vi" ? "Thông tin cá nhân & Mật khẩu" : "Profile & Password"}
            </h2>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div>
                <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                  Display name
                </label>
                <input
                  type="text"
                  required
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px]"
                />
              </div>
              <div>
                <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                  Email / Username
                </label>
                <input
                  type="text"
                  disabled
                  value={user ? `${user.email} (@${user.username})` : ""}
                  className="w-full rounded-[8px] border border-[var(--border-subtle)] bg-[var(--bg-muted)] px-3 py-2 text-[13px] text-[var(--text-muted)]"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 border-t border-[var(--border-subtle)] pt-4 md:grid-cols-2">
              <div>
                <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                  Current password (optional)
                </label>
                <input
                  type="password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px]"
                />
              </div>
              <div>
                <label className="mb-1 block text-[12px] font-medium text-[var(--text-secondary)]">
                  New password (min 8 chars)
                </label>
                <input
                  type="password"
                  minLength={8}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="w-full rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px]"
                />
              </div>
            </div>

            <button
              type="submit"
              className="rounded-[8px] bg-[var(--primary-bg)] px-4 py-2 text-[13px] font-semibold text-[var(--primary-fg)] hover:opacity-90"
            >
              {locale === "vi" ? "Lưu thay đổi" : "Save changes"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}

/**
 * Authenticated Settings page.
 */
export default function SettingsPage() {
  return (
    <AuthGuard>
      <Suspense fallback={<LoadingSkeleton rows={4} />}>
        <SettingsContent />
      </Suspense>
    </AuthGuard>
  );
}
