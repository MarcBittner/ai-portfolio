import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { existsSync, readFileSync } from "node:fs";
import { extname, join } from "node:path";
import { gatewayAsk } from "./llm";
import { runGraphql } from "./schema";
import { Tracker } from "./store";

const PUBLIC = join(__dirname, "..", "..", "public");
const sessions = new Map<string, Tracker>();

function trackerFor(req: IncomingMessage): Tracker {
  const id = String(req.headers["x-session"] ?? "anon").slice(0, 40);
  const now = Date.now();
  for (const [k, t] of sessions) if (now - t.touched > 30 * 60_000) sessions.delete(k);
  if (sessions.size > 200 && !sessions.has(id)) sessions.delete(sessions.keys().next().value as string);
  let t = sessions.get(id);
  if (!t) { t = new Tracker(); sessions.set(id, t); }
  t.touched = now;
  return t;
}

const send = (res: ServerResponse, code: number, body: unknown) => {
  res.writeHead(code, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
};
const visitor = (req: IncomingMessage) => String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "anon").split(",")[0].trim();

async function readBody(req: IncomingMessage): Promise<{ query?: string; variables?: Record<string, unknown> }> {
  let s = "";
  for await (const c of req) { s += c; if (s.length > 50_000) throw new Error("body too large"); }
  return s ? JSON.parse(s) : {};
}

export async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true, name: "agent-native-issue-tracker" });
    if (url.pathname === "/graphql" && req.method === "POST") {
      const b = await readBody(req);
      if (typeof b.query !== "string") return send(res, 400, { errors: [{ message: "query is required" }] });
      const result = await runGraphql(trackerFor(req), () => gatewayAsk(visitor(req)), b.query, b.variables);
      return send(res, 200, result);
    }
    if (url.pathname === "/reset" && req.method === "POST") {
      sessions.delete(String(req.headers["x-session"] ?? "anon").slice(0, 40));
      return send(res, 200, { ok: true });
    }
    const file = url.pathname === "/" ? "index.html" : url.pathname.slice(1);
    const path = join(PUBLIC, file);
    if (!path.startsWith(PUBLIC) || !existsSync(path)) { res.writeHead(404); return res.end("not found"); }
    const types: Record<string, string> = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css" };
    res.writeHead(200, { "content-type": `${types[extname(path)] ?? "text/plain"}; charset=utf-8` });
    res.end(readFileSync(path));
  } catch (e) {
    send(res, 400, { errors: [{ message: e instanceof Error ? e.message : String(e) }] });
  }
}

if (require.main === module) {
  const port = Number(process.env.PORT ?? 8080);
  createServer(handle).listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
}
