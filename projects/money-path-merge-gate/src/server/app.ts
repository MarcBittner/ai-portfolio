import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize, sep } from "node:path";
import { CHANGES, PATHS, runGate } from "../engine/gate.js";
import { allOn, BALANCE, MARKETS, place, quote, SWITCH_EFFECT, type Switches, type TicketInput } from "../engine/ticket.js";

const MAX_SESSIONS = 500;
const TYPES: Record<string, string> = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml" };

export function createApp(webDir: string): Server {
  const sessions = new Map<string, Switches>();

  function switchesFor(req: IncomingMessage): Switches {
    const id = String(req.headers["x-session"] ?? "").slice(0, 64);
    let s = sessions.get(id);
    if (!s) {
      s = allOn();
      if (!id) return s;
      if (sessions.size >= MAX_SESSIONS) sessions.delete(sessions.keys().next().value!);
      sessions.set(id, s);
    }
    return s;
  }

  function send(res: ServerResponse, status: number, body: unknown) {
    res.writeHead(status, { "content-type": "application/json", "cache-control": "private, no-store" });
    res.end(JSON.stringify(body));
  }

  async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
    let raw = "";
    for await (const chunk of req) {
      raw += chunk;
      if (raw.length > 4096) throw new Error("request too large");
    }
    const parsed = JSON.parse(raw || "{}");
    if (!parsed || typeof parsed !== "object") throw new Error("expected a JSON object");
    return parsed;
  }

  return createServer(async (req, res) => {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    try {
      if (path === "/health") return send(res, 200, { ok: true });
      if (path === "/api/state") {
        return send(res, 200, {
          changes: CHANGES, paths: PATHS, markets: MARKETS, balance: BALANCE,
          switches: switchesFor(req), effects: SWITCH_EFFECT,
        });
      }
      if (req.method === "POST") {
        const b = await body(req);
        if (path === "/api/gate") {
          const change = CHANGES.find((c) => c.id === b.id);
          return change ? send(res, 200, runGate(change)) : send(res, 404, { error: "unknown change" });
        }
        const input = { market: String(b.market), side: b.side, dollars: Number(b.dollars), leverage: Number(b.leverage) } as TicketInput;
        if (path === "/api/quote") return send(res, 200, quote(input));
        if (path === "/api/order") return send(res, 200, place(input, switchesFor(req)));
        if (path === "/api/switch") {
          const s = switchesFor(req);
          if (!Object.hasOwn(s, String(b.path))) return send(res, 404, { error: "unknown money path" });
          s[b.path as keyof Switches] = b.on === true;
          return send(res, 200, s);
        }
      }
      if (path.startsWith("/api/")) return send(res, 404, { error: "not found" });
      let file = normalize(join(webDir, path === "/" ? "index.html" : path));
      if (!file.startsWith(webDir + sep)) file = join(webDir, "index.html");
      const data = await readFile(file).catch(() => null);
      if (!data) return send(res, 404, { error: "not found" });
      res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
      res.end(data);
    } catch (e) {
      send(res, 422, { error: e instanceof Error ? e.message : "bad request" });
    }
  });
}
