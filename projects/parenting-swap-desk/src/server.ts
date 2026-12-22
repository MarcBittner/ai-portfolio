import { createReadStream, statSync } from "node:fs";
import { createServer } from "node:http";
import { extname, join, normalize, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { createApp } from "./app.js";

const web = fileURLToPath(new URL("../web", import.meta.url));
const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml" };
const handle = createApp();

createServer(async (req, res) => {
  const path = new URL(req.url ?? "/", "http://x").pathname;
  const send = (status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify(body));
  };
  if (path === "/health") return send(200, { ok: true });
  if (path.startsWith("/api/")) {
    let raw = "";
    for await (const chunk of req) {
      raw += chunk;
      if (raw.length > 4000) return send(413, { error: "Too long" });
    }
    let body: Record<string, unknown> = {};
    try {
      if (raw) body = JSON.parse(raw) ?? {};
    } catch {
      return send(400, { error: "Bad JSON" });
    }
    const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "").split(",")[0];
    const result = await handle(req.method ?? "GET", path, body, visitor);
    return send(result.status, result.body);
  }
  let file = join(web, normalize(path));
  if (!file.startsWith(web + sep) || !statSync(file, { throwIfNoEntry: false })?.isFile()) file = join(web, "index.html");
  res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
  createReadStream(file).pipe(res);
}).listen(Number(process.env.PORT ?? 8080));
