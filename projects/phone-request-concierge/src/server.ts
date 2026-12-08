import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { existsSync, readFileSync } from "node:fs";
import { extname, join } from "node:path";
import { SAMPLES } from "./data";
import { PROVIDERS } from "./dispatch";
import { gatewayAsk } from "./llm";
import { runGraphql } from "./graphql";
import { incidentNote, verdict } from "./monitor";
import { runEval, EvalReport } from "./eval";
import { records, submitCall } from "./service";
import { OUTAGE, simulate } from "./sim";

const PUBLIC = join(__dirname, "..", "..", "public");
let evalCache: EvalReport | null = null;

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
const aiFor = (req: IncomingMessage, b: Record<string, unknown>) => (b.useModel === false ? undefined : gatewayAsk(visitor(req)));
const providerIds = (x: unknown) => (Array.isArray(x) ? x.map(String).filter((id) => PROVIDERS.some((p) => p.id === id)) : []);

export async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true, name: "phone-request-concierge" });
    if (url.pathname === "/graphql" && req.method === "POST") {
      const b = await readBody(req);
      return send(res, 200, await runGraphql(String(b.query ?? ""), b.variables as Record<string, unknown> | undefined, aiFor(req, b)));
    }
    if (url.pathname.startsWith("/api/")) {
      if (url.pathname === "/api/state" && req.method === "GET") {
        return send(res, 200, { samples: SAMPLES.map(({ id, title, transcript }) => ({ id, title, transcript })), providers: PROVIDERS, outage: OUTAGE, llm: Boolean(process.env.LLM_GATEWAY_URL) });
      }
      if (url.pathname === "/api/calls" && req.method === "GET") return send(res, 200, records());
      if (url.pathname === "/api/calls" && req.method === "POST") {
        const b = await readBody(req);
        const transcript = String(b.transcript ?? "").slice(0, 1200);
        if (!transcript.trim()) return send(res, 400, { error: "empty transcript" });
        const callId = String(b.callId ?? "").slice(0, 60) || `call-${Date.now().toString(36)}`;
        return send(res, 200, await submitCall(callId, transcript, providerIds(b.down), aiFor(req, b)));
      }
      if (url.pathname === "/api/reliability" && req.method === "POST") {
        const b = await readBody(req);
        const single = simulate("single"), failover = simulate("failover");
        const v = verdict(single, failover);
        return send(res, 200, { single, failover, meets: v.meets, slo: v.slo, note: await incidentNote(v, aiFor(req, b)) });
      }
      if (url.pathname === "/api/eval" && req.method === "GET") {
        evalCache ??= runEval();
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
