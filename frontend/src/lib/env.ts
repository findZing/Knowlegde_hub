/**
 * Environment configuration helpers for Knowledge Hub frontend.
 * All external service URLs come from NEXT_PUBLIC_* environment variables.
 */

const DEFAULT_API_BASE_URL = "http://localhost:8000/api/v1";
const DEFAULT_MCP_URL = "http://localhost:8000/mcp";

/**
 * Return the configured backend REST API base URL (without trailing slash).
 *
 * @returns Backend `/api/v1` base URL.
 */
export function getApiBaseUrl(): string {
  const raw = process.env.NEXT_PUBLIC_API_BASE_URL || DEFAULT_API_BASE_URL;
  return raw.replace(/\/+$/, "");
}

/**
 * Return the configured Streamable HTTP MCP server endpoint URL.
 *
 * @returns Full `/mcp` URL shown in Settings snippets.
 */
export function getMcpServerUrl(): string {
  const raw =
    process.env.NEXT_PUBLIC_MCP_PUBLIC_URL ||
    process.env.NEXT_PUBLIC_MCP_URL ||
    DEFAULT_MCP_URL;
  return raw.replace(/\/+$/, "");
}
