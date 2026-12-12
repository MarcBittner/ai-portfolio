import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFileSync } from "node:fs";
import { SCENARIOS } from "./data.js";
import { ApprovalRequired, Blocked, apply, review } from "./engine.js";
import { runEval } from "./evaluate.js";
import { explain, findingFacts, planFacts } from "./llm.js";
import { MAX_BYTES, PlanError } from "./model.js";

const page = readFileSync("public/index.html", "utf8");

class HttpError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function readBody(req: IncomingMessage): Promise<Record<string, any>> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > MAX_BYTES + 2000) throw new HttpError(413, "request too large");
  }
  try {
    const d = JSON.parse(raw || "{}");
    if (d === null || typeof d !== "object" || Array.isArray(d)) throw new Error("not an object");
    return d;
  } catch {
    throw new HttpError(400, "request body must be a JSON object");
  }
}

function docText(b: Record<string, any>): string {
  if (typeof b.text === "string") return b.text;
  const id = typeof b.scenario === "string" ? b.scenario : "release-2026-12";
  if (!(id in SCENARIOS)) throw new HttpError(404, "unknown scenario");
  return SCENARIOS[id].text;
}

export async function handle(method: string, path: string, body: () => Promise<Record<string, any>>, visitor: string): Promise<[number, unknown, string?]> {
  const route = `${method} ${path}`;
  if (route === "GET /health") return [200, { status: "ok", llm_gateway: Boolean(process.env.LLM_GATEWAY_URL) }];
  if (route === "GET /") return [200, page, "text/html; charset=utf-8"];
  if (route === "GET /api/scenarios") return [200, { scenarios: Object.values(SCENARIOS).map((s) => ({ id: s.id, title: s.title, blurb: s.blurb, guided: s.guided })) }];
  if (method === "GET" && path.startsWith("/api/scenario/")) {
    const id = decodeURIComponent(path.slice("/api/scenario/".length));
    if (!(id in SCENARIOS)) throw new HttpError(404, "unknown scenario");
    return [200, { id, text: SCENARIOS[id].text }];
  }
  if (route === "GET /api/eval") return [200, runEval()];
  if (route === "POST /api/review") return [200, review(docText(await body()))];
  if (route === "POST /api/explain") {
    const b = await body();
    if (b.kind !== "plan" && b.kind !== "finding") throw new HttpError(422, "kind must be plan or finding");
    const rev = review(docText(b));
    let facts: string, template: string, tokens: number;
    if (b.kind === "plan") {
      [facts, template] = planFacts(rev);
      tokens = 90;
    } else {
      const f = rev.findings.find((x: any) => x.id === b.id);
      if (!f) throw new HttpError(404, "no such finding");
      [facts, template] = findingFacts(f);
      tokens = 70;
    }
    const out = await explain(facts, template, visitor, tokens);
    return [200, { text: out.text, tier: out.tier, label: out.label, grounded: out.grounded }];
  }
  if (route === "POST /api/apply") {
    const b = await body();
    const target = b.target === "requested" ? "requested" : "proposed";
    return [200, apply(docText(b), target, String(b.approver ?? "").slice(0, 80), String(b.plan_hash ?? "").slice(0, 64))];
  }
  throw new HttpError(404, "not found");
}

function respond(res: ServerResponse, status: number, data: unknown, type = "application/json"): void {
  res.writeHead(status, { "content-type": type, "x-content-type-options": "nosniff" });
  res.end(typeof data === "string" ? data : JSON.stringify(data));
}

export function serve(port: number) {
  return createServer(async (req, res) => {
    const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "").split(",")[0].trim();
    try {
      const [status, data, type] = await handle(req.method ?? "GET", (req.url ?? "/").split("?")[0], () => readBody(req), visitor);
      respond(res, status, data, type);
    } catch (e) {
      if (e instanceof HttpError) return respond(res, e.status, { error: e.message });
      if (e instanceof PlanError || e instanceof ApprovalRequired) return respond(res, 422, { error: e.message });
      if (e instanceof Blocked) return respond(res, 409, { error: e.message, findings: e.findings });
      console.error(e);
      respond(res, 500, { error: "internal error" });
    }
  }).listen(port);
}

if (process.argv[1]?.endsWith("server.js")) serve(Number(process.env.PORT ?? 8080));
