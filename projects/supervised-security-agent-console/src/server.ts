import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { existsSync, readFileSync } from "node:fs";
import { extname, join } from "node:path";
import { EvalReport, runEval } from "./eval";
import { gatewayAsk } from "./llm";
import { explain, FIXES } from "./remediation";
import { Run } from "./run";
import { Ask } from "./types";

const PUBLIC = join(__dirname, "..", "..", "public");
const runs = new Map<string, { run: Run; touched: number }>();
let evalCache: EvalReport | null = null;

const sessionId = (req: IncomingMessage) => String(req.headers["x-session"] ?? "anon").slice(0, 40);

function current(req: IncomingMessage): Run | undefined {
  const now = Date.now();
  for (const [k, v] of runs) if (now - v.touched > 30 * 60_000) runs.delete(k);
  const e = runs.get(sessionId(req));
  if (e) e.touched = now;
  return e?.run;
}

const send = (res: ServerResponse, code: number, body: unknown) => {
  res.writeHead(code, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
};

async function readBody(req: IncomingMessage): Promise<Record<string, unknown>> {
  let s = "";
  for await (const c of req) { s += c; if (s.length > 100_000) throw new Error("body too large"); }
  return s ? (JSON.parse(s) as Record<string, unknown>) : {};
}

const visitor = (req: IncomingMessage) => String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "anon").split(",")[0]?.trim() ?? "anon";
const modelFor = (req: IncomingMessage, use: unknown): Ask | undefined => (use === false ? undefined : gatewayAsk(visitor(req)));

export async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true, name: "supervised-security-agent-console" });
    if (url.pathname.startsWith("/api/")) {
      const run = current(req);
      if (url.pathname === "/api/state" && req.method === "GET") {
        return send(res, 200, { run: run?.view() ?? null, llm: Boolean(process.env.LLM_GATEWAY_URL) });
      }
      if (url.pathname === "/api/run/start" && req.method === "POST") {
        const b = await readBody(req);
        const r = new Run({ verify: b.verify !== false, autoApprove: false });
        runs.set(sessionId(req), { run: r, touched: Date.now() });
        await r.advance(modelFor(req, b.useModel));
        return send(res, 200, r.view());
      }
      if (url.pathname === "/api/run/decide" && req.method === "POST") {
        if (!run) return send(res, 400, { error: "no run yet" });
        const b = await readBody(req);
        await run.decide(b.approve === true, b.all === true, modelFor(req, b.useModel));
        return send(res, 200, run.view());
      }
      if (url.pathname === "/api/run/kill" && req.method === "POST") {
        if (!run) return send(res, 400, { error: "no run yet" });
        run.kill();
        return send(res, 200, run.view());
      }
      if (url.pathname === "/api/finding" && req.method === "POST") {
        const b = await readBody(req);
        const f = run?.finding(String(b.id));
        if (!f) return send(res, 400, { error: "unknown finding" });
        const why = await explain(modelFor(req, b.useModel), f.title, f.severity, f.evidence, f.reasons);
        return send(res, 200, { fix: FIXES[f.cls], why });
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
