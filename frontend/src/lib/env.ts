/**
 * Environment configuration helpers for Knowledge Hub frontend.
 * All external service URLs and runtime parameters are loaded strictly from
 * `NEXT_PUBLIC_*` environment variables with fail-fast validation (no hardcoded fallbacks).
 */

/**
 * Validate that a required `NEXT_PUBLIC_*` environment variable is non-empty.
 *
 * @param name - Environment variable name for diagnostics.
 * @param value - Value injected at build/runtime via `process.env.NEXT_PUBLIC_*`.
 * @returns Trimmed non-empty string value.
 * @throws Error if the variable is missing or empty.
 */
function requirePublicEnv(name: string, value: string | undefined): string {
  const trimmed = value?.trim();
  if (!trimmed) {
    throw new Error(
      `Missing required environment variable "${name}". Configure it in .env before running or building the frontend.`,
    );
  }
  return trimmed;
}

/**
 * Validate and parse a positive integer `NEXT_PUBLIC_*` environment variable.
 *
 * @param name - Environment variable name for diagnostics.
 * @param value - Value injected via `process.env.NEXT_PUBLIC_*`.
 * @returns Parsed positive integer.
 * @throws Error if missing, non-numeric, or <= 0.
 */
function requirePositiveIntEnv(name: string, value: string | undefined): number {
  const raw = requirePublicEnv(name, value);
  const parsed = Number(raw);
  if (!Number.isInteger(parsed) || parsed <= 0) {
    throw new Error(
      `Invalid environment variable "${name}"="${raw}". Must be a positive integer.`,
    );
  }
  return parsed;
}

/**
 * Return the configured backend REST API base URL (without trailing slash).
 *
 * @returns Backend `/api/v1` base URL.
 */
export function getApiBaseUrl(): string {
  const raw = requirePublicEnv(
    "NEXT_PUBLIC_API_BASE_URL",
    process.env.NEXT_PUBLIC_API_BASE_URL,
  );
  return raw.replace(/\/+$/, "");
}

/**
 * Return the configured Streamable HTTP MCP server endpoint URL.
 *
 * @returns Full `/mcp` URL shown in Settings snippets.
 */
export function getMcpServerUrl(): string {
  const raw = requirePublicEnv(
    "NEXT_PUBLIC_MCP_PUBLIC_URL",
    process.env.NEXT_PUBLIC_MCP_PUBLIC_URL,
  );
  return raw.replace(/\/+$/, "");
}

export interface SseReconnectConfig {
  baseMs: number;
  maxMs: number;
}

/**
 * Return SSE exponential backoff reconnect timings from `.env`.
 *
 * @returns Initial and maximum SSE reconnect intervals in milliseconds.
 */
export function getSseReconnectConfig(): SseReconnectConfig {
  const baseMs = requirePositiveIntEnv(
    "NEXT_PUBLIC_SSE_RECONNECT_BASE_MS",
    process.env.NEXT_PUBLIC_SSE_RECONNECT_BASE_MS,
  );
  const maxMs = requirePositiveIntEnv(
    "NEXT_PUBLIC_SSE_RECONNECT_MAX_MS",
    process.env.NEXT_PUBLIC_SSE_RECONNECT_MAX_MS,
  );
  return { baseMs, maxMs: Math.max(baseMs, maxMs) };
}
