import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { existsSync, readFileSync } from "node:fs";
import { extname, join } from "node:path";
import { adjudicate, coverageState } from "./adjudicate";
import { classifyRules } from "./classify";
import { BENEFITS, CODES, GRACE_DAYS, PLANS, SCENARIOS } from "./data";
import { PRODUCTION, report } from "./eval";
import { Ledger, claimId } from "./ledger";
import { gatewayAsk, resolveUnmapped } from "./llm";
import { Classified, Mapped, Scenario } from "./types";

const PUBLIC = join(__dirname, "..", "..", "public");
const sessions = new Map<string, Ledger>();
let evalCache: ReturnType<typeof report> | undefined;

function ledgerFor(req: IncomingMessage): Ledger {
  const id = String(req.headers["x-session"] ?? "anon").slice(0, 40);
  const now = Date.now();
  for (const [k, l] of sessions) if (now - l.touched > 30 * 60_000) sessions.delete(k);
  if (sessions.size > 200 && !sessions.has(id)) sessions.delete(sessions.keys().next().value as string);
  let l = sessions.get(id);
  if (!l) { l = new Ledger(); sessions.set(id, l); }
  l.touched = now;
  return l;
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
const scenario = (id: unknown): Scenario | undefined => SCENARIOS.find((s) => s.id === id);

function view(l: Ledger) {
  return l.members.map((m) => {
    const plan = PLANS.find((p) => p.id === m.planId)!;
    return { id: m.id, pet: m.pet, plan: plan.name, discountPct: plan.discountPct, standing: m.standing, daysPastDue: m.daysPastDue, coverage: coverageState(m),
      benefits: plan.benefits.map((b) => ({ code: b.code, name: BENEFITS.find((x) => x.code === b.code)!.name, limit: b.limit, used: m.used[b.code] ?? 0 })) };
  });
}

export async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true, name: "wellness-plan-claims-desk" });
    if (url.pathname.startsWith("/api/")) {
      const led = ledgerFor(req);
      if (url.pathname === "/api/state" && req.method === "GET") {
        return send(res, 200, {
          scenarios: SCENARIOS.map(({ id, title, story, memberId, lines }) => ({ id, title, story, memberId, lines })),
          members: view(led), graceDays: GRACE_DAYS, codes: [...CODES, "NONE"], llm: Boolean(process.env.LLM_GATEWAY_URL),
          posted: [...led.posted.values()].map((p) => ({ claimId: p.claimId, memberCents: p.adjudication.memberCents, planCents: p.adjudication.planCents })),
        });
      }
      if (url.pathname === "/api/reset" && req.method === "POST") {
        sessions.delete(String(req.headers["x-session"] ?? "anon").slice(0, 40));
        return send(res, 200, { ok: true });
      }
      if (url.pathname === "/api/claim" && req.method === "POST") {
        const b = await readBody(req);
        const sc = scenario(b.scenario);
        if (!sc) return send(res, 400, { error: "unknown scenario" });
        const member = led.member(sc.memberId);
        const ruled = sc.lines.map(classifyRules);
        const useModel = b.useModel === true;
        const { lines, note } = useModel ? await resolveUnmapped(ruled, gatewayAsk(visitor(req))) : { lines: ruled, note: "" };
        const adjudication = adjudicate(member, lines);
        const review = lines.map((l, i) => (l.source === "rules" ? -1 : i)).filter((i) => i >= 0);
        return send(res, 200, { scenario: sc.id, claimId: claimId(member.id, lines), lines, adjudication, review, note, coverage: adjudication.coverage });
      }
      if (url.pathname === "/api/post" && req.method === "POST") {
        const b = await readBody(req);
        const sc = scenario(b.scenario);
        if (!sc) return send(res, 400, { error: "unknown scenario" });
        const codes = b.codes as unknown;
        if (!Array.isArray(codes) || codes.length !== sc.lines.length) return send(res, 400, { error: "codes must list one code per line" });
        const confirmed = new Set(Array.isArray(b.confirmed) ? (b.confirmed as number[]) : []);
        const valid = new Set<string>([...CODES, "NONE"]);
        const lines: Classified[] = [];
        for (let i = 0; i < sc.lines.length; i++) {
          const code = codes[i];
          if (typeof code !== "string" || !valid.has(code)) return send(res, 400, { error: `line ${i + 1}: "${String(code)}" is not a catalog code` });
          const ruled = classifyRules(sc.lines[i]);
          if (ruled.code === code) { lines.push(ruled); continue; }
          if (!confirmed.has(i)) return send(res, 409, { error: `line ${i + 1} differs from the rules and needs staff confirmation` });
          lines.push({ ...sc.lines[i], code: code as Mapped, source: "staff", why: "confirmed by staff" });
        }
        const r = led.post(sc.memberId, lines);
        return send(res, 200, { duplicate: r.duplicate, claimId: r.posted.claimId, adjudication: r.posted.adjudication, members: view(led) });
      }
      if (url.pathname === "/api/eval" && req.method === "GET") {
        evalCache ??= report();
        return send(res, 200, { ...evalCache, production: PRODUCTION });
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
