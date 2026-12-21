import { createServer } from "node:http";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { AGENT_CARD, App, readJson, sendJson } from "./app.js";
import { ApiError, Gateway, KEYS } from "./core.js";

const here = dirname(fileURLToPath(import.meta.url));
const page = readFileSync(join(here, "..", "..", "public", "index.html"));
let app = new App(new Gateway());

export const server = createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", "http://x");
  const h = req.headers as Record<string, string | undefined>;
  try {
    if (req.method === "GET" && url.pathname === "/health") return sendJson(res, 200, { status: "ok" });
    if (req.method === "GET" && url.pathname === "/") { res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }); return res.end(page); }
    if (req.method === "GET" && url.pathname === "/.well-known/agent.json") return sendJson(res, 200, AGENT_CARD);
    if (req.method === "GET" && url.pathname === "/demo-keys")
      return sendJson(res, 200, Object.entries(KEYS).map(([key, p]) => ({ key, principal: p.id, kind: p.kind, scopes: p.scopes })));
    if (req.method === "POST" && url.pathname === "/demo-reset") { app = new App(new Gateway()); return sendJson(res, 200, { reset: true }); }
    if (req.method === "GET" && url.pathname === "/v2/events") {
      app.gw.authenticate(h.authorization ?? (url.searchParams.get("key") ? `Bearer ${url.searchParams.get("key")}` : undefined), "read");
      res.writeHead(200, { "Content-Type": "text/event-stream", "Cache-Control": "no-cache", Connection: "keep-alive" });
      const last = Number(h["last-event-id"] ?? url.searchParams.get("after") ?? 0) || 0;
      const write = (e: { seq: number; type: string; data: unknown }) => res.write(`id: ${e.seq}\nevent: ${e.type}\ndata: ${JSON.stringify(e.data)}\n\n`);
      for (const e of app.gw.eventsAfter(last)) write(e);
      const off = app.gw.subscribe(write);
      req.on("close", off);
      return;
    }
    if (req.method === "POST" && url.pathname === "/mcp") {
      const out = app.mcp(h.authorization, await readJson(req));
      if (out === null) { res.writeHead(202); return res.end(); }
      return sendJson(res, 200, out);
    }
    if (req.method === "POST" && url.pathname === "/a2a") return sendJson(res, 200, app.a2a(h.authorization, await readJson(req)));
    const body = req.method === "POST" ? await readJson(req) : {};
    const r = app.rest(req.method ?? "GET", url.pathname, url.searchParams, h, body);
    return sendJson(res, r.status, r.body, r.headers);
  } catch (e) {
    if (e instanceof ApiError) return sendJson(res, e.status, { error: { code: e.code, message: e.message } }, e.headers);
    console.error(e);
    sendJson(res, 500, { error: { code: "internal", message: "Unexpected error" } });
  }
});

if (process.argv[1] === fileURLToPath(import.meta.url)) server.listen(Number(process.env.PORT ?? 8080), () => console.log("listening"));
