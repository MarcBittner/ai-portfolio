import { createServer } from "node:http";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { Api } from "./router";

export function createApp(api = new Api(), publicDir = join(__dirname, "..", "public")) {
  return createServer(async (rq, rs) => {
    const url = new URL(rq.url ?? "/", "http://x");
    if (rq.method === "GET" && (url.pathname === "/" || url.pathname === "/app.js")) {
      const index = url.pathname === "/";
      rs.writeHead(200, { "content-type": index ? "text/html; charset=utf-8" : "text/javascript" });
      return rs.end(readFileSync(join(publicDir, index ? "index.html" : "app.js")));
    }
    let raw = "";
    for await (const chunk of rq) {
      raw += chunk;
      if (raw.length > 12000) { rs.writeHead(413).end(); return; }
    }
    let body: unknown;
    try { body = raw ? JSON.parse(raw) : undefined; } catch { rs.writeHead(400, { "content-type": "application/json" }); return rs.end('{"error":"invalid JSON"}'); }
    const res = api.handle(rq.method ?? "GET", url.pathname, body);
    rs.writeHead(res.status, { "content-type": "application/json" });
    rs.end(JSON.stringify(res.body));
  });
}
