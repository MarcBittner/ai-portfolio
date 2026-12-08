import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { existsSync, readFileSync } from "node:fs";
import { extname, join } from "node:path";
import { SAMPLES } from "./data";
import { Tenant, effectsFor } from "./engine";
import { runEval, EvalReport } from "./eval";
import { LIBRARY, productize } from "./library";
import { gatewayAsk } from "./llm";
import { ruleLine } from "./rules";
import { SAMPLE_QUERY, SDL, run } from "./schema";
import { scope } from "./scoper";

const PUBLIC = join(__dirname, "..", "..", "public");
const tenants = new Map<string, Tenant>();
let evalCache: EvalReport | null = null;

const sidOf = (req: IncomingMessage) => String(req.headers["x-session"] ?? "anon").slice(0, 40);
function tenant(req: IncomingMessage): Tenant {
  const id = sidOf(req), now = Date.now();
  for (const [k, t] of tenants) if (now - t.touched > 30 * 60_000) tenants.delete(k);
  if (tenants.size > 200 && !tenants.has(id)) tenants.delete(tenants.keys().next().value as string);
  let t = tenants.get(id);
  if (!t) { t = new Tenant(); tenants.set(id, t); }
  t.touched = now;
  return t;
}

const send = (res: ServerResponse, code: number, body: unknown) => {
  res.writeHead(code, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
};
async function readBody(req: IncomingMessage): Promise<Record<string, unknown>> {
  let s = "";
  for await (const c of req) { s += c; if (s.length > 20_000) throw new Error("body too large"); }
  return s ? (JSON.parse(s) as Record<string, unknown>) : {};
}
const visitor = (req: IncomingMessage) => String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "anon").split(",")[0].trim();

export async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true, name: "headless-erp-workflow-scoper" });
    if (url.pathname.startsWith("/api/")) {
      const t = tenant(req);
      if (url.pathname === "/api/state" && req.method === "GET") {
        return send(res, 200, { samples: SAMPLES, modules: LIBRARY, sdl: SDL, query: SAMPLE_QUERY, llm: Boolean(process.env.LLM_GATEWAY_URL), rules: t.rules.map(ruleLine) });
      }
      if (url.pathname === "/api/scope" && req.method === "POST") {
        const b = await readBody(req);
        const ask = String(b.ask ?? "").slice(0, 1200);
        if (!ask.trim()) return send(res, 400, { error: "empty ask" });
        const s = await scope(ask, b.useModel === false ? undefined : gatewayAsk(visitor(req)));
        t.rules = s.rules;
        t.decisions.clear();
        return send(res, 200, {
          ...s, lines: s.rules.map(ruleLine), fit: productize(s.rules),
          outcomes: t.orders.map((o) => ({ id: o.id, customer: o.customer, channel: o.channel, country: o.country, total: o.total, status: t.status(o), effects: effectsFor(o, t.rules) })),
        });
      }
      if (url.pathname === "/api/graphql" && req.method === "POST") {
        const b = await readBody(req);
        return send(res, 200, await run(t, String(b.query ?? ""), b.variables as Record<string, unknown> | undefined));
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
