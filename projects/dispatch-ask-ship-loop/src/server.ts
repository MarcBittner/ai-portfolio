import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { existsSync, readFileSync } from "node:fs";
import { extname, join } from "node:path";
import { ASKS, PATCHES } from "./data";
import { questionsFor, presentFacts } from "./gaps";
import { narrate, shipReport } from "./loop";
import { gatewayAsk } from "./llm";
import { commentary, reviewCode, RULES } from "./review";
import { SWEEP_MIN } from "./sim";
import { runEval, EvalReport } from "./eval";
import { Job } from "./types";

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

export async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true, name: "dispatch-ask-ship-loop" });
    if (url.pathname.startsWith("/api/")) {
      if (url.pathname === "/api/state" && req.method === "GET") {
        return send(res, 200, { asks: ASKS, patches: PATCHES.map(({ id, title, code }) => ({ id, title, code })), llm: Boolean(process.env.LLM_GATEWAY_URL), sweepMin: SWEEP_MIN });
      }
      if (url.pathname === "/api/scope" && req.method === "POST") {
        const b = await readBody(req);
        const ask = String(b.ask ?? "").slice(0, 600);
        if (!ask.trim()) return send(res, 400, { error: "empty ask" });
        const q = await questionsFor(ask, aiFor(req, b));
        return send(res, 200, { ...q, present: presentFacts(ask) });
      }
      if (url.pathname === "/api/ship" && req.method === "POST") {
        const b = await readBody(req);
        const equipment = (["van", "truck", "flatbed"].includes(String(b.equipment)) ? String(b.equipment) : "flatbed") as Job["equipment"];
        const target = Math.min(120, Math.max(1, Number(b.target) || 10));
        const { report, events } = shipReport(equipment, target);
        const note = await narrate(report, aiFor(req, b));
        return send(res, 200, { report, note, events });
      }
      if (url.pathname === "/api/review" && req.method === "POST") {
        const b = await readBody(req);
        const p = PATCHES.find((x) => x.id === b.id);
        const code = p ? p.code : String(b.code ?? "").slice(0, 3000);
        if (!code.trim()) return send(res, 400, { error: "no code" });
        const flags = reviewCode(code);
        return send(res, 200, { flags: flags.map((id) => ({ id, why: RULES[id].why })), clean: flags.length === 0, commentary: await commentary(code, flags, aiFor(req, b)) });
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
