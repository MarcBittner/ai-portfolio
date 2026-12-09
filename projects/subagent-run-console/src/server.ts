import { createReadStream } from "node:fs";
import { IncomingMessage, ServerResponse, createServer } from "node:http";
import { join } from "node:path";
import { Plan } from "./agents";
import { BUSINESS, INBOUND } from "./data";
import { evaluate } from "./eval";
import { gatewayAsk } from "./llm";
import { Result, execute, replay } from "./runner";
import { AGENTS, TOOLS } from "./tools";
import { NO_FAULTS } from "./types";

const PUBLIC = join(__dirname, "..", "..", "public");
const FILES: Record<string, string> = { "/": "index.html", "/app.js": "app.js", "/style.css": "style.css" };
const TYPES: Record<string, string> = { html: "text/html; charset=utf-8", js: "text/javascript", css: "text/css" };
const MAX_RUNS = 200;

const runs = new Map<string, { result: Result; plan: Plan }>();
let counter = 0;
let report: ReturnType<typeof evaluate> | undefined;

function json(res: ServerResponse, status: number, body: unknown) {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}

async function readBody(req: IncomingMessage): Promise<any> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 4096) throw new Error("request too large");
  }
  return JSON.parse(raw || "{}");
}

export function app() {
  return createServer(async (req, res) => {
    const path = (req.url ?? "/").split("?")[0];
    try {
      if (path === "/health") return json(res, 200, { status: "ok", runs: runs.size });
      if (req.method === "GET" && FILES[path]) {
        const file = FILES[path];
        res.writeHead(200, { "content-type": TYPES[file.split(".").pop()!] });
        return void createReadStream(join(PUBLIC, file)).pipe(res);
      }
      if (path === "/api/state") {
        const tools = Object.entries(TOOLS).map(([name, t]) => ({ name, description: t.description, sideEffect: t.sideEffect }));
        return json(res, 200, { business: BUSINESS, inbound: INBOUND, agents: AGENTS, tools, model: Boolean(process.env.LLM_GATEWAY_URL) });
      }
      if (path === "/api/eval") return json(res, 200, await (report ??= evaluate()));
      if (path === "/api/runs" && req.method === "POST") {
        const body = await readBody(req);
        const inbound = INBOUND.find((i) => i.id === body.inbound);
        if (!inbound) return json(res, 400, { error: "unknown message id" });
        const faults = { ...NO_FAULTS };
        for (const k of Object.keys(faults) as (keyof typeof faults)[]) faults[k] = body.faults?.[k] === true;
        const memory = body.afternoonMemory === true ? ["Owner feedback: afternoon visits only, mornings are for commercial jobs"] : [];
        const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "").split(",")[0];
        const plan: Plan = { inbound, faults, memory, ask: gatewayAsk(visitor) };
        const result = await execute(`run-${++counter}`, plan);
        runs.set(result.runId, { result, plan });
        if (runs.size > MAX_RUNS) runs.delete(runs.keys().next().value!);
        const { ledger, ...rest } = result;
        return json(res, 200, { ...rest, memory, sent: ledger.sent, bookings: ledger.bookings, refunds: ledger.refunds });
      }
      const m = path.match(/^\/api\/runs\/(run-\d+)\/replay$/);
      if (m && req.method === "POST") {
        const saved = runs.get(m[1]);
        return saved ? json(res, 200, await replay(saved.result, saved.plan)) : json(res, 404, { error: "run expired; start a new one" });
      }
      json(res, 404, { error: "not found" });
    } catch (e) {
      json(res, 400, { error: (e as Error).message });
    }
  });
}

if (require.main === module) {
  const port = Number(process.env.PORT ?? 8080);
  app().listen(port, () => console.log(`listening on ${port}`));
}
