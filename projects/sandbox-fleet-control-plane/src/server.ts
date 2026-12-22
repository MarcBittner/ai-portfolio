import { readFileSync } from "node:fs";
import { createServer, IncomingMessage, Server, ServerResponse } from "node:http";
import { join } from "node:path";
import { Refused } from "./fleet";
import { IMAGES } from "./images";
import { ACTIONS, act, newSession, Session } from "./session";

const MAX_SESSIONS = 200;

function send(res: ServerResponse, status: number, body: unknown): void {
  const html = typeof body === "string";
  res.writeHead(status, { "content-type": html ? "text/html; charset=utf-8" : "application/json", "cache-control": "no-store" });
  res.end(html ? body : JSON.stringify(body));
}

async function readJson(req: IncomingMessage): Promise<Record<string, any>> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 4096) throw new Refused("body too large", 413);
  }
  try {
    const value = JSON.parse(raw || "{}");
    if (value && typeof value === "object" && !Array.isArray(value)) return value;
  } catch {
    /* refused below */
  }
  throw new Refused("body must be a JSON object", 400);
}

export function createApp(): Server {
  const page = readFileSync(join(__dirname, "..", "..", "public", "index.html"), "utf8");
  const sessions = new Map<string, Session>();
  const session = (req: IncomingMessage): Session => {
    const id = String(req.headers["x-session"] ?? "shared").slice(0, 64);
    let s = sessions.get(id);
    if (!s) {
      s = newSession();
      sessions.set(id, s);
      if (sessions.size > MAX_SESSIONS) sessions.delete(sessions.keys().next().value as string);
    }
    return s;
  };
  const state = (s: Session) => ({ ...s.fleet.view(), rollout: s.rollout, images: Object.values(IMAGES).map(({ version, summary }) => ({ version, summary })) });

  return createServer(async (req, res) => {
    try {
      const path = (req.url ?? "/").split("?")[0];
      if (req.method === "GET" && path === "/health") return send(res, 200, { status: "ok" });
      if (req.method === "GET" && path === "/") return send(res, 200, page);
      if (req.method === "GET" && path === "/api/state") return send(res, 200, state(session(req)));
      if (req.method === "POST" && path === "/api/reset") {
        sessions.delete(String(req.headers["x-session"] ?? "shared").slice(0, 64));
        return send(res, 200, { state: state(session(req)) });
      }
      if (req.method === "POST" && path.startsWith("/api/actions/")) {
        const args = await readJson(req);
        const s = session(req);
        const result = act(s, path.slice("/api/actions/".length), args);
        return send(res, 200, { result: result ?? null, state: state(s) });
      }
      // Model Context Protocol (JSON-RPC): the same actions, offered to agents as tools.
      if (req.method === "POST" && path === "/mcp") {
        const msg = await readJson(req);
        const reply = (body: object) => send(res, 200, { jsonrpc: "2.0", id: msg.id ?? null, ...body });
        if (msg.method === "initialize") return reply({ result: { protocolVersion: "2025-06-18", capabilities: { tools: {} }, serverInfo: { name: "sandbox-fleet", version: "0.1.0" } } });
        if (msg.method === "tools/list") {
          const tools = Object.entries(ACTIONS).map(([name, a]) => ({ name, description: a.description, inputSchema: { type: "object", properties: Object.fromEntries(a.args.map((k) => [k, { type: k === "minutes" ? "integer" : "string" }])), required: a.args } }));
          return reply({ result: { tools } });
        }
        if (msg.method === "tools/call") {
          try {
            const out = act(session(req), String(msg.params?.name), msg.params?.arguments ?? {});
            return reply({ result: { content: [{ type: "text", text: JSON.stringify(out ?? "ok") }], isError: false } });
          } catch (e) {
            if (!(e instanceof Refused)) throw e;
            return reply({ result: { content: [{ type: "text", text: e.message }], isError: true } });
          }
        }
        return reply({ error: { code: -32601, message: "method not found" } });
      }
      send(res, 404, { error: "not found" });
    } catch (e) {
      if (e instanceof Refused) return send(res, e.status, { error: e.message });
      console.error(e);
      send(res, 500, { error: "internal error" });
    }
  });
}

if (require.main === module) {
  const port = Number(process.env.PORT ?? 8080);
  createApp().listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
}
