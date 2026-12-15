import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { gzipSync } from "node:zlib";
import { extname, join, normalize } from "node:path";
import { initialJsGzipBytes, JS_BUDGET_BYTES, readManifest } from "./budget";

const WEB = join(__dirname, "..", "web");
const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript",
  ".css": "text/css",
  ".svg": "image/svg+xml",
  ".json": "application/json",
};
const COMPRESSIBLE = new Set([".html", ".js", ".css", ".svg", ".json"]);
const cache = new Map<string, { raw: Buffer; gz: Buffer }>();

function budget() {
  try {
    return { jsGzipBytes: initialJsGzipBytes(WEB, readManifest(WEB)), limitBytes: JS_BUDGET_BYTES };
  } catch {
    return { jsGzipBytes: null, limitBytes: JS_BUDGET_BYTES };
  }
}
const measured = budget();

async function asset(rel: string) {
  const hit = cache.get(rel);
  if (hit) return hit;
  const raw = await readFile(join(WEB, rel));
  const entry = { raw, gz: gzipSync(raw) };
  cache.set(rel, entry);
  return entry;
}

createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", "http://x");
  if (url.pathname === "/health") {
    res.writeHead(200, { "content-type": "text/plain" }).end("ok");
    return;
  }
  if (url.pathname === "/api/budget") {
    res.writeHead(200, { "content-type": "application/json", "cache-control": "no-store" }).end(JSON.stringify(measured));
    return;
  }
  let rel = normalize(url.pathname === "/" ? "/index.html" : url.pathname).replace(/^(\.\.[/\\])+/, "");
  const status = 200;
  let body;
  try {
    body = await asset(rel);
  } catch {
    rel = "/index.html";
    body = await asset(rel);
  }
  const ext = extname(rel);
  const gzip = COMPRESSIBLE.has(ext) && String(req.headers["accept-encoding"] ?? "").includes("gzip");
  const headers: Record<string, string | number> = {
    "content-type": TYPES[ext] ?? "application/octet-stream",
    "access-control-allow-origin": "*",
    "cache-control": rel.startsWith("/assets/") ? "public, max-age=31536000, immutable" : "no-cache",
    vary: "accept-encoding",
  };
  if (gzip) headers["content-encoding"] = "gzip";
  const payload = gzip ? body.gz : body.raw;
  headers["content-length"] = payload.length;
  res.writeHead(status, headers).end(payload);
}).listen(Number(process.env.PORT ?? 8080), process.env.HOST ?? "0.0.0.0");
