/**
 * Project Share & Members / AI Agent Bots Modal.
 */

"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Bot, Trash2, UserPlus } from "lucide-react";
import { useApp } from "@/context/app-context";
import { Modal } from "@/components/ui/modal";
import { ErrorBanner } from "@/components/ui/states";
import { authApi, projectsApi } from "@/services/api";
import type { AgentBot, Project, ProjectMember } from "@/types/api";

interface ShareMembersModalProps {
  project: Project | null;
  open: boolean;
  onClose: () => void;
  onUpdated?: () => void;
}

/**
 * Modal for project owners to invite human editors/viewers, attach AI Agent Bots,
 * change member roles, and remove members.
 */
export function ShareMembersModal({ project, open, onClose, onUpdated }: ShareMembersModalProps) {
  const { locale } = useApp();
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [bots, setBots] = useState<AgentBot[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [inviteMode, setInviteMode] = useState<"user" | "bot">("user");
  const [identifier, setIdentifier] = useState("");
  const [role, setRole] = useState<"editor" | "viewer">("editor");
  const [selectedBotId, setSelectedBotId] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const canManage = project?.role === "owner";

  const loadData = useCallback(async () => {
    if (!project) return;
    setLoading(true);
    setError(null);
    try {
      const [mList, bList] = await Promise.all([
        projectsApi.listMembers(project.id),
        authApi.listBots().catch(() => [] as AgentBot[]),
      ]);
      setMembers(mList);
      setBots(bList);
      if (bList.length > 0 && !selectedBotId) {
        setSelectedBotId(bList[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load members.");
    } finally {
      setLoading(false);
    }
  }, [project, selectedBotId]);

  useEffect(() => {
    if (open && project) void loadData();
  }, [open, project, loadData]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!project) return;
    setSubmitting(true);
    setError(null);
    try {
      if (inviteMode === "user") {
        await projectsApi.addMember(project.id, {
          username_or_email: identifier.trim(),
          role,
        });
        setIdentifier("");
      } else {
        if (!selectedBotId) return;
        await projectsApi.addMember(project.id, {
          bot_id: selectedBotId,
          role: "agent",
        });
      }
      await loadData();
      onUpdated?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add member.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={locale === "vi" ? "Chia sẻ & Thành viên Project" : "Share Project & Members"}
      subtitle={project?.name}
      maxWidthClass="max-w-lg"
    >
      <div className="space-y-4">
        {error ? <ErrorBanner message={error} /> : null}

        {canManage ? (
          <div className="rounded-[10px] border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3.5">
            <div className="mb-3 flex gap-1.5">
              <button
                type="button"
                onClick={() => setInviteMode("user")}
                className={`inline-flex items-center gap-1.5 rounded-[7px] px-2.5 py-1 text-[12px] font-medium ${
                  inviteMode === "user"
                    ? "bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-muted)]"
                }`}
              >
                <UserPlus className="h-3.5 w-3.5" />
                {locale === "vi" ? "Người dùng" : "User"}
              </button>
              <button
                type="button"
                onClick={() => setInviteMode("bot")}
                className={`inline-flex items-center gap-1.5 rounded-[7px] px-2.5 py-1 text-[12px] font-medium ${
                  inviteMode === "bot"
                    ? "bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-muted)]"
                }`}
              >
                <Bot className="h-3.5 w-3.5" />
                AI Agent Bot
              </button>
            </div>

            <form onSubmit={handleAdd} className="flex flex-wrap items-center gap-2">
              {inviteMode === "user" ? (
                <>
                  <input
                    type="text"
                    required
                    value={identifier}
                    onChange={(e) => setIdentifier(e.target.value)}
                    placeholder={locale === "vi" ? "Username hoặc email..." : "Username or email..."}
                    className="min-w-[180px] flex-1 rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-1.5 text-[13px]"
                  />
                  <select
                    value={role}
                    onChange={(e) => setRole(e.target.value as "editor" | "viewer")}
                    className="rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-2.5 py-1.5 text-[13px]"
                  >
                    <option value="editor">Editor</option>
                    <option value="viewer">Viewer</option>
                  </select>
                </>
              ) : (
                <select
                  value={selectedBotId}
                  onChange={(e) => setSelectedBotId(e.target.value)}
                  className="min-w-[200px] flex-1 rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-1.5 text-[13px]"
                >
                  {bots.length === 0 ? (
                    <option value="">
                      {locale === "vi"
                        ? "Chưa có Bot (tạo trong Settings -> AI Agent Bots)"
                        : "No bots yet (create one in Settings -> AI Agent Bots)"}
                    </option>
                  ) : (
                    bots.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.display_name} (@{b.handle})
                      </option>
                    ))
                  )}
                </select>
              )}
              <button
                type="submit"
                disabled={submitting || (inviteMode === "bot" && !selectedBotId)}
                className="rounded-[8px] bg-[var(--primary-bg)] px-3.5 py-1.5 text-[12px] font-medium text-[var(--primary-fg)] hover:opacity-90 disabled:opacity-50"
              >
                {locale === "vi" ? "Thêm" : "Invite"}
              </button>
            </form>
          </div>
        ) : null}

        <div className="space-y-2">
          <p className="text-[11px] font-bold uppercase tracking-[0.06em] text-[var(--text-muted)]">
            {locale === "vi" ? `Danh sách (${members.length})` : `Access List (${members.length})`}
          </p>
          {loading ? (
            <p className="py-4 text-center text-[12px] text-[var(--text-muted)]">Loading...</p>
          ) : (
            <div className="divide-y divide-[var(--border-subtle)] rounded-[10px] border border-[var(--border-subtle)]">
              {members.map((m) => (
                <div key={m.id} className="flex items-center justify-between gap-3 px-3.5 py-2.5">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <span
                      className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold ${
                        m.member_type === "agent"
                          ? "bg-[var(--primary-bg)] text-[var(--primary-fg)]"
                          : "bg-[var(--bg-muted)] text-[var(--text-primary)]"
                      }`}
                    >
                      {m.member_type === "agent" ? (
                        <Bot className="h-3.5 w-3.5" />
                      ) : (
                        m.display_name.slice(0, 1).toUpperCase()
                      )}
                    </span>
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        <p className="truncate text-[13px] font-medium">{m.display_name}</p>
                        {m.member_type === "agent" ? (
                          <span className="rounded bg-[var(--primary-bg)] px-1.5 py-0.5 font-mono text-[9px] font-semibold text-[var(--primary-fg)]">
                            AI AGENT
                          </span>
                        ) : null}
                      </div>
                      <p className="truncate text-[11px] text-[var(--text-muted)]">
                        @{m.username_or_handle}
                        {m.email ? ` · ${m.email}` : ""}
                      </p>
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    {canManage && m.role !== "owner" && m.member_type === "user" ? (
                      <select
                        value={m.role}
                        onChange={async (e) => {
                          if (!project) return;
                          await projectsApi.updateMemberRole(
                            project.id,
                            m.id,
                            e.target.value as "editor" | "viewer",
                          );
                          await loadData();
                          onUpdated?.();
                        }}
                        className="rounded-[6px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1 text-[11px]"
                      >
                        <option value="editor">editor</option>
                        <option value="viewer">viewer</option>
                      </select>
                    ) : (
                      <span className="rounded-[6px] border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-2 py-0.5 font-mono text-[11px] uppercase text-[var(--text-secondary)]">
                        {m.role}
                      </span>
                    )}
                    {canManage && m.role !== "owner" ? (
                      <button
                        type="button"
                        onClick={async () => {
                          if (!project) return;
                          await projectsApi.removeMember(project.id, m.id);
                          await loadData();
                          onUpdated?.();
                        }}
                        title="Remove"
                        className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--danger-bg)] hover:text-[var(--danger)]"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </Modal>
  );
}
