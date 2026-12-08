import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { readFileSync, existsSync } from "node:fs";
import { join, extname } from "node:path";
import { runEval, EvalReport } from "./eval";
import { gatewayAsk } from "./llm";
import { Pipeline } from "./pipeline";
import { scenarios } from "./scenarios";

const PUBLIC = join(__dirname, "..", "..", "public");
const sessions = new Map<string, Pipeline>();
let evalCache: EvalReport | null = null;

const sid = (req: IncomingMessage) => String(req.headers["x-session"] ?? "anon").slice(0, 40);

function session(req: IncomingMessage): Pipeline {
  const id = sid(req);
  const now = Date.now();
  for (const [k, p] of sessions) if (now - p.touched > 30 * 60_000) sessions.delete(k);
  if (sessions.size > 200 && !sessions.has(id)) sessions.delete(sessions.keys().next().value as string);
  let p = sessions.get(id);
  if (!p) { p = new Pipeline(); sessions.set(id, p); }
  p.touched = now;
  return p;
}

const send = (res: ServerResponse, code: number, body: unknown) => {
  res.writeHead(code, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
};

async function readBody(req: IncomingMessage): Promise<Record<string, unknown>> {
  let s = "";
  for await (const c of req) { s += c; if (s.length > 50_000) throw new Error("body too large"); }
  return s ? (JSON.parse(s) as Record<string, unknown>) : {};
}

const visitor = (req: IncomingMessage) => String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "anon").split(",")[0].trim();

export async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true, name: "channel-stock-drift-agent" });
    if (url.pathname.startsWith("/api/")) {
      const p = session(req);
      const ask = (b: Record<string, unknown>) => (b.useModel === false ? undefined : gatewayAsk(visitor(req)));
      if (url.pathname === "/api/state" && req.method === "GET") {
        return send(res, 200, { scenarios: scenarios().map(({ id, title, story }) => ({ id, title, story })), run: p.world ? p.snapshot() : null, llm: Boolean(process.env.LLM_GATEWAY_URL) });
      }
      if (url.pathname === "/api/reset" && req.method === "POST") { sessions.delete(sid(req)); return send(res, 200, { ok: true }); }
      if (url.pathname === "/api/run" && req.method === "POST") {
        const b = await readBody(req);
        await p.load(String(b.scenario), ask(b));
        return send(res, 200, p.snapshot());
      }
      if (url.pathname === "/api/explain" && req.method === "POST") {
        const b = await readBody(req);
        return send(res, 200, await p.explainFinding(String(b.id), ask(b)));
      }
      if (url.pathname === "/api/decide" && req.method === "POST") {
        const b = await readBody(req);
        return send(res, 200, p.decide(String(b.id), b.approve === true));
      }
      if (url.pathname === "/api/eval" && req.method === "GET") {
        evalCache ??= await runEval();
        return send(res, 200, evalCache);
      }
      return send(res, 404, { error: "not found" });
    }
    const file = url.pathname === "/" ? "index.html" : url.pathname.slice(1);
    const path = join(PUBLIC, file);
    if (!path.startsWith(PUBLIC) || !existsSync(path)) { res.writeHead(404); return res.end("not found"); }
    const types: Record<string, string> = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css" };
    res.writeHead(200, { "content-type": `${types[extname(path)] ?? "text/plain"}; charset=utf-8` });
    res.end(readFileSync(path));
  } catch (e) {
    send(res, 400, { error: e instanceof Error ? e.message : String(e) });
  }
}

if (require.main === module) {
  const port = Number(process.env.PORT ?? 8080);
  createServer(handle).listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
}
