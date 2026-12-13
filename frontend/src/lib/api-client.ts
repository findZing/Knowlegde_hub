/**
 * Typed HTTP client for Knowledge Hub FastAPI backend with automatic JWT refresh,
 * structured error handling, and multipart upload support.
 */

import { getApiBaseUrl } from "@/lib/env";
import type { ApiErrorBody, AuthSessionResponse } from "@/types/api";

const STORAGE_ACCESS_KEY = "kh_access_token_v1";
const STORAGE_REFRESH_KEY = "kh_refresh_token_v1";

/**
 * Custom Error class carrying standardized backend error codes and HTTP status.
 */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown>;

  constructor(
    status: number,
    code: string,
    message: string,
    details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

/**
 * Read persisted JWT access token from browser storage safely.
 *
 * @returns Access token string or null.
 */
export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(STORAGE_ACCESS_KEY);
  } catch {
    return null;
  }
}

/**
 * Read persisted JWT refresh token from browser storage safely.
 *
 * @returns Refresh token string or null.
 */
export function getRefreshToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(STORAGE_REFRESH_KEY);
  } catch {
    return null;
  }
}

/**
 * Persist both access and refresh tokens into localStorage.
 *
 * @param accessToken - Short-lived JWT access token.
 * @param refreshToken - Rotating refresh token.
 */
export function setAuthTokens(accessToken: string, refreshToken: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(STORAGE_ACCESS_KEY, accessToken);
    window.localStorage.setItem(STORAGE_REFRESH_KEY, refreshToken);
  } catch {
    // Ignore storage quota / privacy mode failures gracefully.
  }
}

/**
 * Clear persisted authentication tokens from localStorage.
 */
export function clearAuthTokens(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(STORAGE_ACCESS_KEY);
    window.localStorage.removeItem(STORAGE_REFRESH_KEY);
  } catch {
    // Ignore storage errors.
  }
}

let refreshPromise: Promise<string | null> | null = null;

async function attemptTokenRefresh(): Promise<string | null> {
  if (refreshPromise) return refreshPromise;
  const refresh = getRefreshToken();
  if (!refresh) return null;

  refreshPromise = (async () => {
    try {
      const resp = await fetch(`${getApiBaseUrl()}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refresh }),
      });
      if (!resp.ok) {
        clearAuthTokens();
        return null;
      }
      const data = (await resp.json()) as AuthSessionResponse;
      setAuthTokens(data.access_token, data.refresh_token);
      return data.access_token;
    } catch {
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

export interface ApiRequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  formData?: FormData;
  params?: Record<string, string | number | boolean | null | undefined>;
  auth?: boolean;
  signal?: AbortSignal;
}

function buildUrl(
  path: string,
  params?: Record<string, string | number | boolean | null | undefined>,
): string {
  const base = getApiBaseUrl();
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = new URL(`${base}${normalizedPath}`);
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== "") {
        url.searchParams.set(k, String(v));
      }
    }
  }
  return url.toString();
}

/**
 * Execute an HTTP request against the Knowledge Hub backend API.
 * Automatically attaches Bearer JWT, refreshes once on 401, and parses structured errors.
 *
 * @param path - Endpoint path relative to `/api/v1` (e.g. `'/projects'`).
 * @param options - HTTP method, JSON body or FormData, query params, and AbortSignal.
 * @returns Parsed JSON response typed as `T`.
 * @throws ApiError on non-2xx responses or network errors.
 */
export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const { method = "GET", body, formData, params, auth = true, signal } = options;
  const url = buildUrl(path, params);

  const execute = async (token: string | null): Promise<Response> => {
    const headers: Record<string, string> = {};
    if (auth && token) {
      headers.Authorization = `Bearer ${token}`;
    }
    let fetchBody: BodyInit | undefined;
    if (formData) {
      fetchBody = formData;
    } else if (body !== undefined) {
      headers["Content-Type"] = "application/json";
      fetchBody = JSON.stringify(body);
    }
    return fetch(url, { method, headers, body: fetchBody, signal });
  };

  let resp: Response;
  try {
    resp = await execute(auth ? getAccessToken() : null);
    if (resp.status === 401 && auth && getRefreshToken()) {
      const nextToken = await attemptTokenRefresh();
      if (nextToken) {
        resp = await execute(nextToken);
      }
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new ApiError(
      0,
      "NETWORK_ERROR",
      "Unable to reach Knowledge Hub API server. Check backend connection.",
    );
  }

  if (resp.status === 204) {
    return undefined as T;
  }

  const contentType = resp.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");
  if (!resp.ok) {
    if (isJson) {
      const errBody = (await resp.json().catch(() => null)) as ApiErrorBody | null;
      if (errBody?.error) {
        throw new ApiError(
          resp.status,
          errBody.error.code,
          errBody.error.message,
          errBody.error.details || {},
        );
      }
    }
    throw new ApiError(resp.status, "HTTP_ERROR", `Request failed with status ${resp.status}.`);
  }

  if (isJson) {
    return (await resp.json()) as T;
  }
  return (await resp.text()) as T;
}

/**
 * Download an authenticated binary file from the API and trigger a browser download.
 *
 * @param apiRelativeOrFullUrl - Backend path (e.g. `/projects/.../download`) or absolute URL.
 * @param fallbackFileName - Filename used if server omits `Content-Disposition`.
 */
export async function downloadAuthenticatedFile(
  apiRelativeOrFullUrl: string,
  fallbackFileName: string,
): Promise<void> {
  const token = getAccessToken();
  const url = apiRelativeOrFullUrl.startsWith("http")
    ? apiRelativeOrFullUrl
    : apiRelativeOrFullUrl.startsWith("/api/v1")
      ? `${getApiBaseUrl().replace(/\/api\/v1$/, "")}${apiRelativeOrFullUrl}`
      : buildUrl(apiRelativeOrFullUrl);

  const resp = await fetch(url, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!resp.ok) {
    throw new ApiError(resp.status, "DOWNLOAD_FAILED", "Failed to download file.");
  }
  const blob = await resp.blob();
  const objectUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objectUrl;
  a.download = fallbackFileName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objectUrl);
}
