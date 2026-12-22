import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { handle } from "./app.js";

const root = resolve(fileURLToPath(import.meta.url), "../../../public");
const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", "http://x");
  if (url.pathname === "/health" || url.pathname.startsWith("/api/")) {
    let body = "";
    for await (const chunk of req) {
      body += chunk;
      if (body.length > 20_000) { res.writeHead(413).end(); return; }
    }
    const out = handle(req.method ?? "GET", url.pathname, body);
    res.writeHead(out.status, { "content-type": "application/json" }).end(JSON.stringify(out.body));
    return;
  }
  const file = join(root, url.pathname === "/" ? "index.html" : url.pathname);
  try {
    if (!file.startsWith(root + sep)) throw new Error("outside root");
    const data = await readFile(file);
    res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" }).end(data);
  } catch {
    res.writeHead(404).end("not found");
  }
}).listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
