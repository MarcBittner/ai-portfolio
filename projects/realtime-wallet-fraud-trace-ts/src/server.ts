import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { pathToFileURL } from "node:url";
import type { IncomingMessage, ServerResponse } from "node:http";
import { Sandbox, SCENARIOS, brief } from "./sandbox.ts";
import type { Scenario } from "./sandbox.ts";
import { walletOf } from "./ledger.ts";

const MAX_SESSIONS = 30;
const MAX_TRAFFIC = 20_000;
const MAX_BODY = 2048;
const PAGE = new URL("../public/index.html", import.meta.url);

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += c.length;
    if (size > MAX_BODY) throw new Error("too large");
    chunks.push(c);
  }
  const text = Buffer.concat(chunks).toString("utf8");
  return text ? JSON.parse(text) : {};
}

function send(res: ServerResponse, code: number, data: unknown): void {
  res.writeHead(code, { "content-type": "application/json", "cache-control": "no-store" });
  res.end(JSON.stringify(data));
}

export function createApp() {
  const sandboxes = new Map<string, Sandbox>();
  const sandboxFor = (sid: string): Sandbox => {
    let s = sandboxes.get(sid);
    if (s) sandboxes.delete(sid);
    else {
      s = new Sandbox();
      while (sandboxes.size >= MAX_SESSIONS) sandboxes.delete(sandboxes.keys().next().value as string);
    }
    sandboxes.set(sid, s);
    return s;
  };

  return createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://x");
    const header = req.headers["x-session"];
    const sid = (url.searchParams.get("session") ?? (Array.isArray(header) ? header[0] : header) ?? "default").slice(0, 40);
    try {
      if (url.pathname === "/health") return send(res, 200, { ok: true });
      if (url.pathname === "/" && req.method === "GET") {
        res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
        return void res.end(await readFile(PAGE));
      }
      if (url.pathname === "/api/stream" && req.method === "GET") {
        const sb = sandboxFor(sid);
        res.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-store", connection: "keep-alive" });
        let seen = -1;
        const tick = () => {
          if (sb.version !== seen) {
            seen = sb.version;
            res.write(`data: ${JSON.stringify(sb.state())}\n\n`);
          }
        };
        tick();
        const timer = setInterval(tick, 300);
        req.on("close", () => clearInterval(timer));
        return;
      }
      if (url.pathname === "/api/state" && req.method === "GET") return send(res, 200, sandboxFor(sid).state());
      if (url.pathname === "/api/trace" && req.method === "GET") {
        const sb = sandboxFor(sid);
        const player = (url.searchParams.get("player") ?? "").slice(0, 60);
        const entries = sb.ledger.trace(player);
        if (!entries.length) return send(res, 404, { error: "no entries for that player" });
        return send(res, 200, {
          player,
          balance: sb.ledger.balance(walletOf(player)),
          entries: entries.map((e) => ({ ...brief(e), lines: e.lines, idem: e.idem })),
          alerts: sb.rules.alerts.filter((a) => a.player === player),
          chain: sb.ledger.verify(),
        });
      }
      if (req.method !== "POST") return send(res, 404, { error: "not found" });
      const sb = sandboxFor(sid);
      const b = await body(req);
      if (url.pathname === "/api/traffic") {
        const n = Math.min(MAX_TRAFFIC, Math.max(1, Number(b.events) || 1000));
        return send(res, 200, sb.traffic(n));
      }
      if (url.pathname === "/api/scenario") {
        const s = String(b.name);
        if (!SCENARIOS.includes(s as Scenario)) return send(res, 400, { error: "unknown scenario", known: SCENARIOS });
        return send(res, 200, sb.run(s as Scenario));
      }
      if (url.pathname === "/api/tamper") {
        const seq = Number(b.seq);
        if (!sb.tamper(seq)) return send(res, 400, { error: "no such entry" });
        return send(res, 200, { verify: sb.ledger.verify() });
      }
      if (url.pathname === "/api/reset") {
        sandboxes.delete(sid);
        return send(res, 200, { ok: true });
      }
      return send(res, 404, { error: "not found" });
    } catch (e) {
      if (!res.headersSent) send(res, 400, { error: e instanceof Error ? e.message : "bad request" });
    }
  });
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const port = Number(process.env.PORT ?? 3000);
  createApp().listen(port, () => console.log(`listening on ${port}`));
}
