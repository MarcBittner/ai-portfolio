import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { existsSync, readFileSync } from "node:fs";
import { extname, join } from "node:path";
import { modeFromEnv, profileFor } from "./deploy";
import { gatewayAsk } from "./llm";
import { PEOPLE_IDS, personFor, run, SCENARIOS, tenantsView } from "./orchestrator";
import { Mode } from "./types";

const PUBLIC = join(__dirname, "..", "..", "public");
const send = (res: ServerResponse, code: number, body: unknown) => {
  res.writeHead(code, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
};
async function readBody(req: IncomingMessage): Promise<Record<string, unknown>> {
  let s = "";
  for await (const c of req) { s += c; if (s.length > 50_000) throw new Error("body too large"); }
  return s ? (JSON.parse(s) as Record<string, unknown>) : {};
}
const visitor = (req: IncomingMessage) => String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "anon").split(",")[0]?.trim() ?? "anon";
const TYPES: Record<string, string> = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css" };

export async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true, name: "tenant-agent-harness", mode: modeFromEnv() });
    if (url.pathname === "/api/meta") {
      return send(res, 200, {
        mode: modeFromEnv(), people: PEOPLE_IDS.map((id) => ({ id, ...personFor(id) })), tenants: tenantsView(),
        scenarios: Object.entries(SCENARIOS).map(([id, s]) => ({ id, label: s.label, hint: s.hint })),
        profiles: { saas: profileFor("saas"), onprem: profileFor("onprem") }, llm: Boolean(process.env.LLM_GATEWAY_URL),
      });
    }
    if (url.pathname === "/api/run" && req.method === "POST") {
      const b = await readBody(req);
      const mode: Mode = b.mode === "onprem" ? "onprem" : "saas";
      const cfg = typeof b.config === "object" && b.config ? (b.config as Record<string, unknown>) : {};
      const config: Record<string, unknown> = {};
      if (Array.isArray(cfg.tools)) config.tools = cfg.tools.filter((t) => typeof t === "string");
      if (typeof cfg.maxSteps === "number") config.maxSteps = Math.max(1, Math.min(12, cfg.maxSteps));
      if (typeof cfg.useModel === "boolean") config.useModel = cfg.useModel;
      if (Array.isArray(cfg.exportHosts)) config.exportHosts = cfg.exportHosts.filter((t) => typeof t === "string").slice(0, 5);
      return send(res, 200, await run({ person: String(b.person), scenario: String(b.scenario), mode, config, ask: gatewayAsk(visitor(req)) }));
    }
    const file = url.pathname === "/" ? "index.html" : url.pathname.slice(1);
    const path = join(PUBLIC, file);
    if (!path.startsWith(PUBLIC) || !existsSync(path)) { res.writeHead(404); return res.end("not found"); }
    res.writeHead(200, { "content-type": `${TYPES[extname(path)] ?? "text/plain"}; charset=utf-8` });
    res.end(readFileSync(path));
  } catch (e) {
    send(res, 400, { error: (e as Error).message });
  }
}

if (require.main === module) {
  const port = Number(process.env.PORT ?? 8080);
  createServer(handle).listen(port, "0.0.0.0", () => console.log(`tenant-agent-harness on ${port}`));
}
