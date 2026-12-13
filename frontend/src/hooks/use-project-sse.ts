/**
 * Authenticated fetch-based SSE subscription hook for Project realtime events.
 * Uses `Authorization: Bearer <token>` over fetch streaming so JWT never leaks in URLs.
 */

"use client";

import { useEffect, useRef } from "react";
import { getAccessToken } from "@/lib/api-client";
import { getApiBaseUrl, getSseReconnectConfig } from "@/lib/env";

export type SseStatus = "idle" | "connected" | "reconnecting";

export interface ProjectSseEvent {
  event: string;
  data: Record<string, unknown>;
}

/**
 * Subscribe to a project's `/projects/{projectId}/events` SSE stream with auto-reconnect.
 *
 * @param projectId - Active project UUID (null disables streaming).
 * @param onEvent - Callback invoked whenever a project mutation event arrives.
 * @param onStatusChange - Optional callback tracking live connection status.
 */
export function useProjectSse(
  projectId: string | null,
  onEvent: (ev: ProjectSseEvent) => void,
  onStatusChange?: (status: SseStatus) => void,
): void {
  const onEventRef = useRef(onEvent);
  const onStatusRef = useRef(onStatusChange);

  useEffect(() => {
    onEventRef.current = onEvent;
  }, [onEvent]);

  useEffect(() => {
    onStatusRef.current = onStatusChange;
  }, [onStatusChange]);

  useEffect(() => {
    if (!projectId) {
      onStatusRef.current?.("idle");
      return;
    }

    let cancelled = false;
    let controller: AbortController | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;
    const { baseMs, maxMs } = getSseReconnectConfig();
    let backoffMs = baseMs;

    const connect = async () => {
      if (cancelled) return;
      const token = getAccessToken();
      if (!token) {
        onStatusRef.current?.("idle");
        return;
      }

      controller = new AbortController();
      try {
        const resp = await fetch(`${getApiBaseUrl()}/projects/${projectId}/events`, {
          headers: {
            Authorization: `Bearer ${token}`,
            Accept: "text/event-stream",
          },
          signal: controller.signal,
        });

        if (!resp.ok || !resp.body) {
          throw new Error(`SSE HTTP ${resp.status}`);
        }

        backoffMs = baseMs;
        onStatusRef.current?.("connected");

        const reader = resp.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (!cancelled) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });

          const frames = buffer.split("\n\n");
          buffer = frames.pop() ?? "";

          for (const frame of frames) {
            const lines = frame.split("\n");
            let eventName = "message";
            let dataRaw = "";
            for (const line of lines) {
              if (line.startsWith(":")) continue;
              if (line.startsWith("event:")) {
                eventName = line.slice(6).trim();
              } else if (line.startsWith("data:")) {
                dataRaw += line.slice(5).trim();
              }
            }
            if (dataRaw) {
              try {
                const parsed = JSON.parse(dataRaw) as Record<string, unknown>;
                onEventRef.current({ event: eventName, data: parsed });
              } catch {
                // Ignore malformed keep-alive or partial payloads.
              }
            }
          }
        }
      } catch {
        if (cancelled) return;
      }

      if (!cancelled) {
        onStatusRef.current?.("reconnecting");
        retryTimer = setTimeout(connect, backoffMs);
        backoffMs = Math.min(backoffMs * 1.8, maxMs);
      }
    };

    void connect();

    return () => {
      cancelled = true;
      controller?.abort();
      if (retryTimer) clearTimeout(retryTimer);
      onStatusRef.current?.("idle");
    };
  }, [projectId]);
}
