import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { existsSync, readFileSync } from "node:fs";
import { extname, join } from "node:path";
import { clampPlan, LIMITS, SPIKES } from "./capacity";
import { runEval } from "./eval";
import { FIX_IDS } from "./fixes";
import { gate } from "./gate";
import { gatewayAsk } from "./llm";
import { proposeCapacity, proposeRules } from "./propose";
import { RULES_SCENARIOS } from "./scenarios";
import { failing, runSuite, SUITE } from "./suite";

const PUBLIC = join(__dirname, "..", "..", "public");
const evalCache = runEval();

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
const scenario = (id: unknown) => RULES_SCENARIOS.find((s) => s.id === id);
const spike = (id: unknown) => SPIKES.find((s) => s.id === id);

export async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true, name: "fan-drop-launch-gate" });
    if (url.pathname.startsWith("/api/")) {
      if (url.pathname === "/api/state" && req.method === "GET") {
        return send(res, 200, {
          scenarios: RULES_SCENARIOS.map(({ id, title, story }) => ({ id, title, story })),
          spikes: SPIKES, limits: LIMITS, tests: SUITE.length, llm: Boolean(process.env.LLM_GATEWAY_URL),
        });
      }
      if (url.pathname === "/api/eval" && req.method === "GET") return send(res, 200, evalCache);
      if (req.method !== "POST") return send(res, 405, { error: "POST expected" });
      const b = await readBody(req);
      if (url.pathname === "/api/rules/test") {
        const sc = scenario(b.scenario);
        if (!sc) return send(res, 400, { error: "unknown scenario" });
        const results = runSuite(sc.policy);
        return send(res, 200, { results, failing: failing(results).length, policy: sc.policy });
      }
      if (url.pathname === "/api/rules/propose") {
        const sc = scenario(b.scenario);
        if (!sc) return send(res, 400, { error: "unknown scenario" });
        return send(res, 200, await proposeRules(sc.policy, b.useModel === false ? undefined : gatewayAsk(visitor(req)), b.useModel === false));
      }
      if (url.pathname === "/api/capacity") {
        const sp = spike(b.spike);
        if (!sp) return send(res, 400, { error: "unknown spike" });
        return send(res, 200, await proposeCapacity(sp, b.useModel === false ? undefined : gatewayAsk(visitor(req)), b.useModel === false));
      }
      if (url.pathname === "/api/gate") {
        const sc = scenario(b.scenario);
        const sp = spike(b.spike);
        if (!sc || !sp) return send(res, 400, { error: "unknown scenario or spike" });
        const fixes = Array.isArray(b.fixes) ? b.fixes.map(String).filter((f) => FIX_IDS.includes(f)) : [];
        const p = (b.plan ?? {}) as Record<string, unknown>;
        const { plan } = clampPlan({ cacheTtlS: p.cacheTtlS, shards: p.shards, queue: p.queue });
        return send(res, 200, gate(sc.policy, fixes, sp, plan));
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
