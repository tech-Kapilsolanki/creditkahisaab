#!/usr/bin/env node
/**
 * Local dev runner for Hisaab Studio + Dual-AI War Room (zero npm deps).
 * Loads .env from repo root, serves docs/ on http://localhost:4173, and routes /api/warroom -> api/warroom.js.
 * Usage: node scripts/dev_warroom.mjs [port]
 */
const http = require("http");
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");

// Load .env if present (without overriding existing process.env)
try {
  const raw = fs.readFileSync(path.join(ROOT, ".env"), "utf8");
  for (const line of raw.split(/\r?\n/)) {
    const m = line.match(/^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$/);
    if (!m) continue;
    const val = m[2].replace(/^(['"])(.*)\1$/, "$2");
    if (!process.env[m[1]]) process.env[m[1]] = val;
  }
} catch {}

const warroomHandler = require(path.join(ROOT, "api", "warroom.js"));
const PORT = Number(process.argv[2] || process.env.PORT || 4173);

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".png": "image/png",
  ".mp4": "video/mp4",
  ".svg": "image/svg+xml",
};

const server = http.createServer(async (req, res) => {
  const urlPath = (req.url || "/").split("?")[0];
  if (urlPath === "/api/warroom" || urlPath === "/api/warroom/") {
    return warroomHandler(req, res);
  }
  const rel = urlPath === "/" ? "docs/index.html" : urlPath.startsWith("/docs/") ? urlPath.slice(1) : path.join("docs", urlPath.replace(/^\/+/, ""));
  const full = path.resolve(ROOT, rel);
  if (!full.startsWith(ROOT) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) {
    res.statusCode = 404;
    res.end("Not found");
    return;
  }
  const ext = path.extname(full).toLowerCase();
  res.setHeader("Content-Type", MIME[ext] || "application/octet-stream");
  fs.createReadStream(full).pipe(res);
});

server.listen(PORT, "127.0.0.1", () => {
  console.log(`Hisaab Studio + War Room running at http://127.0.0.1:${PORT}/#warroom`);
  console.log(`Providers: Claude=${Boolean(process.env.ANTHROPIC_API_KEY)} Gemini=${Boolean(process.env.GEMINI_API_KEY)} AuthLock=${Boolean(process.env.WARROOM_ACCESS_KEY)}`);
});
