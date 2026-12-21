import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { existsSync, readFileSync } from "node:fs";
import { extname, join } from "node:path";
import { audit, Review, summarize } from "./audit";
import { CLAIMS, Claim, DATASETS } from "./data";
import { Platform } from "./platform";
import { Release, SLO, VERSIONS } from "./release";

const PUBLIC = join(__dirname, "..", "..", "public");

interface Session { platform: Platform; release: Release; reviews: Review[]; touched: number }
const sessions = new Map<string, Session>();

function sessionFor(req: IncomingMessage): Session {
  const id = String(req.headers["x-session"] ?? "anon").slice(0, 40);
  const now = Date.now();
  for (const [k, s] of sessions) if (now - s.touched > 30 * 60_000) sessions.delete(k);
  if (sessions.size > 200 && !sessions.has(id)) sessions.delete(sessions.keys().next().value as string);
  let s = sessions.get(id);
  if (!s) { s = { platform: new Platform(), release: new Release(), reviews: [], touched: now }; sessions.set(id, s); }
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

function findings(s: Session) {
  const lines = s.platform.query("claims.line", ["id", "member", "provider", "code", "billed", "day", "units", "bundledWith", "payerNote"]);
  const enc = s.platform.query("claims.encounter", ["id", "minutesOnRecord"]);
  if (!Array.isArray(lines) || !Array.isArray(enc)) throw new Error("platform read failed");
  const minutes = Object.fromEntries(enc.map((r) => [r.id as string, r.minutesOnRecord as number]));
  return audit(lines as unknown as Claim[], minutes);
}

const TYPES: Record<string, string> = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css" };

export async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true, name: "payer-app-release-console" });
    if (url.pathname.startsWith("/api/")) {
      const s = sessionFor(req);
      const p = url.pathname;
      if (p === "/api/state" && req.method === "GET") {
        const f = findings(s);
        return send(res, 200, {
          claims: CLAIMS, findings: f, reviews: s.reviews, summary: summarize(f, s.reviews),
          datasets: DATASETS, gaps: s.platform.gaps, calls: s.platform.calls.slice(-8),
          versions: VERSIONS.map((v) => ({ id: v.id, note: v.note })), live: s.release.live, deploy: s.release.current ?? null, slo: SLO,
        });
      }
      if (p === "/api/reset" && req.method === "POST") { sessions.delete(String(req.headers["x-session"] ?? "anon").slice(0, 40)); return send(res, 200, { ok: true }); }
      if (p === "/api/review" && req.method === "POST") {
        const b = await readBody(req);
        const f = findings(s);
        if (!f.some((x) => x.claimId === b.claimId)) return send(res, 400, { error: "no finding for that claim" });
        if (b.decision !== "uphold" && b.decision !== "release") return send(res, 400, { error: "decision must be uphold or release" });
        s.reviews = s.reviews.filter((r) => r.claimId !== b.claimId);
        s.reviews.push({ claimId: String(b.claimId), decision: b.decision, by: "reviewer" });
        return send(res, 200, { summary: summarize(f, s.reviews) });
      }
      if (p === "/api/platform/query" && req.method === "POST") {
        const b = await readBody(req);
        if (typeof b.dataset !== "string" || !Array.isArray(b.fields)) return send(res, 400, { error: "dataset and fields required" });
        const r = s.platform.query(b.dataset, b.fields.map(String));
        return send(res, 200, Array.isArray(r) ? { rows: r.length, sample: r.slice(0, 2) } : r);
      }
      if (p === "/api/deploy" && req.method === "POST") {
        const b = await readBody(req);
        try { return send(res, 200, s.release.start(String(b.version))); } catch (e) { return send(res, 409, { error: (e as Error).message }); }
      }
      if (p === "/api/deploy/advance" && req.method === "POST") {
        try { return send(res, 200, s.release.advance()); } catch (e) { return send(res, 409, { error: (e as Error).message }); }
      }
      if (p === "/api/deploy/rollback" && req.method === "POST") {
        try { return send(res, 200, s.release.rollback()); } catch (e) { return send(res, 409, { error: (e as Error).message }); }
      }
      return send(res, 404, { error: "not found" });
    }
    const rel = url.pathname === "/" ? "/index.html" : url.pathname;
    const file = join(PUBLIC, rel);
    if (!file.startsWith(PUBLIC) || !existsSync(file)) return send(res, 404, { error: "not found" });
    res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
    res.end(readFileSync(file));
  } catch (e) {
    send(res, 500, { error: (e as Error).message });
  }
}

if (require.main === module) createServer(handle).listen(Number(process.env.PORT ?? 8080));
