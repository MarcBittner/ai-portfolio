import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { existsSync, readFileSync } from "node:fs";
import { extname, join } from "node:path";
import { REVISIONS, STORY } from "./data";
import { FaultPlan, Run } from "./engine";
import { report, total } from "./eval";
import { gatewayAsk } from "./llm";
import { RULES } from "./rules";
import { Agent } from "./types";
import { AGENTS, ReviewResult, diff, review, wordFinding } from "./workflow";

const PUBLIC = join(__dirname, "..", "..", "public");
interface Session { runs: Map<string, { run: Run; result: ReviewResult }>; touched: number }
const sessions = new Map<string, Session>();
let evalCache: Awaited<ReturnType<typeof report>> | undefined;

function sessionFor(req: IncomingMessage): Session {
  const id = String(req.headers["x-session"] ?? "anon").slice(0, 40);
  const now = Date.now();
  for (const [k, s] of sessions) if (now - s.touched > 30 * 60_000) sessions.delete(k);
  if (sessions.size > 200 && !sessions.has(id)) sessions.delete(sessions.keys().next().value as string);
  let s = sessions.get(id);
  if (!s) { s = { runs: new Map(), touched: now }; sessions.set(id, s); }
  s.touched = now;
  return s;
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

function faultPlan(flaky: boolean, down: unknown): FaultPlan {
  const plan: FaultPlan = flaky ? { "agent:zoning": 1, "agent:egress": 2, "agent:accessibility": 1 } : {};
  if (typeof down === "string" && (AGENTS as string[]).includes(down)) plan[`agent:${down as Agent}`] = 99;
  return plan;
}

export async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true, name: "permit-plan-review-agents" });
    if (url.pathname.startsWith("/api/")) {
      const sess = sessionFor(req);
      if (url.pathname === "/api/state" && req.method === "GET") {
        return send(res, 200, { revisions: REVISIONS, story: STORY, rules: RULES, agents: AGENTS, llm: Boolean(process.env.LLM_GATEWAY_URL), reviewed: [...sess.runs.keys()] });
      }
      if (url.pathname === "/api/reset" && req.method === "POST") {
        sessions.delete(String(req.headers["x-session"] ?? "anon").slice(0, 40));
        return send(res, 200, { ok: true });
      }
      if (url.pathname === "/api/review" && req.method === "POST") {
        const b = await readBody(req);
        const rev = REVISIONS.find((r) => r.id === b.revision);
        if (!rev) return send(res, 400, { error: "unknown revision" });
        const faults = faultPlan(b.flaky === true, b.down);
        const prior = sess.runs.get(rev.id);
        const resume = b.mode === "resume" && prior;
        const run = resume ? prior.run.resume(faults) : new Run(`${rev.id}`, faults);
        const result = await review(run, rev);
        sess.runs.set(rev.id, { run, result });
        const a = sess.runs.get("A")?.result;
        const comparison = rev.id === "B" && a && a.status !== "INCOMPLETE" && result.status !== "INCOMPLETE" ? diff(a, result) : null;
        return send(res, 200, { result, resumed: Boolean(resume), diff: comparison });
      }
      if (url.pathname === "/api/comment" && req.method === "POST") {
        const b = await readBody(req);
        const held = sess.runs.get(String(b.revision));
        const finding = held?.result.findings.find((f) => f.id === b.id);
        if (!held || !finding) return send(res, 400, { error: "run the review first" });
        const ask = gatewayAsk(visitor(req));
        if (!ask) return send(res, 400, { error: "no model configured" });
        const rev = REVISIONS.find((r) => r.id === b.revision)!;
        finding.comment = await wordFinding(held.run, rev, finding, ask);
        return send(res, 200, { comment: finding.comment, events: held.result.events });
      }
      if (url.pathname === "/api/eval" && req.method === "GET") {
        evalCache ??= await report();
        return send(res, 200, { classes: evalCache, ...total(evalCache) });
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
