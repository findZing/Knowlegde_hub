import fs from "node:fs";
import path from "node:path";
import type { NextConfig } from "next";

/**
 * Load environment variables from the monorepo root `.env` (without overriding
 * existing process environment variables such as Docker build args).
 */
function loadRootEnv(): void {
  const rootEnvPath = path.resolve(process.cwd(), "..", ".env");
  if (!fs.existsSync(rootEnvPath)) return;
  const content = fs.readFileSync(rootEnvPath, "utf-8");
  for (const rawLine of content.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;
    const eqIdx = line.indexOf("=");
    if (eqIdx === -1) continue;
    const key = line.slice(0, eqIdx).trim();
    if (!key || process.env[key] !== undefined) continue;
    let value = line.slice(eqIdx + 1).trim();
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    process.env[key] = value;
  }
}

loadRootEnv();

const REQUIRED_PUBLIC_ENV_KEYS = [
  "NEXT_PUBLIC_API_BASE_URL",
  "NEXT_PUBLIC_MCP_PUBLIC_URL",
  "NEXT_PUBLIC_SSE_RECONNECT_BASE_MS",
  "NEXT_PUBLIC_SSE_RECONNECT_MAX_MS",
] as const;

const missingKeys = REQUIRED_PUBLIC_ENV_KEYS.filter(
  (key) => !process.env[key]?.trim(),
);
if (missingKeys.length > 0) {
  throw new Error(
    `Missing required frontend environment variable(s): ${missingKeys.join(", ")}. Configure them in .env before running or building Next.js.`,
  );
}

const nextConfig: NextConfig = {
  output: "standalone",
  reactStrictMode: true,
  images: {
    unoptimized: true,
  },
  env: {
    NEXT_PUBLIC_API_BASE_URL: process.env.NEXT_PUBLIC_API_BASE_URL,
    NEXT_PUBLIC_MCP_PUBLIC_URL: process.env.NEXT_PUBLIC_MCP_PUBLIC_URL,
    NEXT_PUBLIC_SSE_RECONNECT_BASE_MS: process.env.NEXT_PUBLIC_SSE_RECONNECT_BASE_MS,
    NEXT_PUBLIC_SSE_RECONNECT_MAX_MS: process.env.NEXT_PUBLIC_SSE_RECONNECT_MAX_MS,
  },
};

export default nextConfig;
