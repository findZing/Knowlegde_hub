/**
 * Launch Next.js `dev` or `start` using `FRONTEND_HOST` and `FRONTEND_PORT`
 * loaded strictly from `.env` (monorepo root or `frontend/.env`) or shell env.
 */

import fs from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendDir = path.resolve(__dirname, "..");
const repoRoot = path.resolve(frontendDir, "..");

/**
 * Parse a simple dotenv file and inject missing keys into `process.env`.
 *
 * @param {string} filePath - Absolute path to a `.env` file.
 */
function loadDotenvFile(filePath) {
  if (!fs.existsSync(filePath)) return;
  const content = fs.readFileSync(filePath, "utf-8");
  for (const rawLine of content.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;
    const eqIdx = line.indexOf("=");
    if (eqIdx === -1) continue;
    const key = line.slice(0, eqIdx).trim();
    if (!key || process.env[key] !== undefined) continue;
    let val = line.slice(eqIdx + 1).trim();
    if (
      (val.startsWith('"') && val.endsWith('"')) ||
      (val.startsWith("'") && val.endsWith("'"))
    ) {
      val = val.slice(1, -1);
    }
    process.env[key] = val;
  }
}

loadDotenvFile(path.join(frontendDir, ".env.local"));
loadDotenvFile(path.join(frontendDir, ".env"));
loadDotenvFile(path.join(repoRoot, ".env"));

const command = process.argv[2];
if (command !== "dev" && command !== "start") {
  console.error("Usage: node scripts/run-next.mjs <dev|start>");
  process.exit(1);
}

const host = (process.env.FRONTEND_HOST || process.env.HOSTNAME || "").trim();
const port = (process.env.FRONTEND_PORT || process.env.PORT || "").trim();

if (!host || !port) {
  console.error(
    "Missing required FRONTEND_HOST or FRONTEND_PORT in .env (or HOSTNAME/PORT in environment).",
  );
  process.exit(1);
}

const nextBin = path.join(
  frontendDir,
  "node_modules",
  ".bin",
  process.platform === "win32" ? "next.cmd" : "next",
);

const child = spawn(nextBin, [command, "--hostname", host, "--port", port], {
  cwd: frontendDir,
  stdio: "inherit",
  env: {
    ...process.env,
    HOST: host,
    HOSTNAME: host,
    PORT: port,
  },
});

child.on("exit", (code, signal) => {
  if (signal) {
    process.kill(process.pid, signal);
    return;
  }
  process.exit(code ?? 0);
});
