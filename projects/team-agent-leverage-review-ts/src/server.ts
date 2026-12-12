import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage } from "node:http";
import { extname, join, normalize } from "node:path";
import { createApp } from "./app.js";
import { httpGateway } from "./llm.js";

const PUBLIC = join(process.cwd(), "public");
const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript",
  ".css": "text/css",
  ".svg": "image/svg+xml",
  ".png": "image/png",
};
const url = process.env.LLM_GATEWAY_URL ?? "";
const app = createApp(url ? httpGateway(url, Number(process.env.LLM_TIMEOUT ?? 90) * 1000) : null);

async function readJson(req: IncomingMessage): Promise<unknown> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 10_000) throw new Error("request too large");
  }
  return raw ? JSON.parse(raw) : {};
}

createServer(async (req, res) => {
  const send = (status: number, data: unknown, type = "application/json") => {
    res.writeHead(status, { "content-type": type, "x-content-type-options": "nosniff" });
    res.end(typeof data === "string" || Buffer.isBuffer(data) ? data : JSON.stringify(data));
  };
  try {
    const { pathname } = new URL(req.url ?? "/", "http://x");
    const method = req.method ?? "GET";
    if (pathname === "/health" || pathname.startsWith("/api/")) {
      const json = method === "POST" ? await readJson(req) : null;
      const visitor = String(req.headers["x-visitor-id"] ?? "");
      const r = await app.handle(method, pathname, json, visitor);
      return send(r.status, r.body);
    }
    const rel = normalize(pathname === "/" ? "/index.html" : pathname);
    if (rel.includes("..")) return send(400, { detail: "bad path" });
    try {
      const file = await readFile(join(PUBLIC, rel));
      return send(200, file, TYPES[extname(rel)] ?? "application/octet-stream");
    } catch {
      return send(404, { detail: "not found" });
    }
  } catch (e) {
    return send(400, { detail: (e as Error).message });
  }
}).listen(Number(process.env.PORT ?? 8080));
