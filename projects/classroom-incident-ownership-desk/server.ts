import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFileSync, existsSync } from "node:fs";
import { join, extname } from "node:path";
import { generateLogs, perMinute, DEPLOYS } from "./lib/sim";
import { firstPage, burnRate } from "./lib/slo";
import { diagnose } from "./lib/diagnose";
import { aiPostmortem } from "./lib/postmortem";
import { VisitorStores, type Release } from "./lib/store";
import { CORPUS } from "./lib/corpus";
import { findUnused, deleteUnused, countLines } from "./lib/deadcode";

const logs = generateLogs();
const stats = perMinute(logs);
const stores = new VisitorStores();
const pmHits = new Map<string, number[]>();
const PUBLIC = join(__dirname, "public");
const TYPES: Record<string, string> = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css" };

function send(res: ServerResponse, code: number, body: unknown, type = "application/json") {
  res.writeHead(code, { "content-type": type, "cache-control": "no-store" });
  res.end(type === "application/json" ? JSON.stringify(body) : (body as string));
}

async function readJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += (c as Buffer).length;
    if (size > 20_000) throw new Error("body too large");
    chunks.push(c as Buffer);
  }
  try {
    return JSON.parse(Buffer.concat(chunks).toString() || "{}");
  } catch {
    return {};
  }
}

function visitorOf(req: IncomingMessage): string {
  return String(req.headers["x-visitor-id"] ?? "anon").slice(0, 64);
}

function allow(visitor: string, limit = 10, windowMs = 3_600_000): boolean {
  const now = Date.now();
  const hits = (pmHits.get(visitor) ?? []).filter((t) => now - t < windowMs);
  if (hits.length >= limit) return false;
  hits.push(now);
  pmHits.set(visitor, hits);
  if (pmHits.size > 2000) pmHits.delete(pmHits.keys().next().value as string);
  return true;
}

async function route(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  const p = url.pathname;
  if (p === "/health") return send(res, 200, { ok: true });
  if (p === "/api/incident") {
    const page = firstPage(stats);
    return send(res, 200, {
      minutes: stats.map((s) => ({ t: s.t, total: s.total, errors: s.errors, rate: s.rate, burn5: burnRate(stats, s.t, 5) })),
      deploys: DEPLOYS,
      page,
    });
  }
  if (p === "/api/logs") {
    const t0 = Number(url.searchParams.get("from") ?? 38);
    return send(res, 200, logs.filter((l) => l.t >= t0 && l.t < t0 + 4 && (l.status >= 500 || l.attempt > 1)).slice(0, 40));
  }
  if (p === "/api/diagnosis") return send(res, 200, diagnose(logs));
  if (p === "/api/postmortem" && req.method === "POST") {
    const v = visitorOf(req);
    if (!allow(v)) return send(res, 429, { error: "ten drafts per hour per visitor" });
    return send(res, 200, await aiPostmortem(diagnose(logs), v));
  }
  if (p === "/api/submissions" && req.method === "POST") {
    const body = await readJson(req);
    const key = String(req.headers["idempotency-key"] ?? "");
    if (!key) return send(res, 400, { error: "Idempotency-Key header required" });
    const release: Release = body.release === "v142" ? "v142" : "v141";
    const { row, deduped } = stores.get(visitorOf(req)).put(key, String(body.student ?? "Student").slice(0, 40), String(body.answer ?? "").slice(0, 200), release);
    return send(res, deduped ? 200 : 201, { id: row.id, deduped, release });
  }
  if (p === "/api/submissions") {
    const s = stores.get(visitorOf(req));
    return send(res, 200, { rows: s.list().slice(-30), duplicates: s.duplicates() });
  }
  if (p === "/api/sweep") {
    const unused = findUnused(CORPUS);
    return send(res, 200, { files: CORPUS, unused, lines: countLines(CORPUS) });
  }
  if (p === "/api/sweep/apply" && req.method === "POST") {
    const { files, removed } = deleteUnused(CORPUS);
    return send(res, 200, { files, removed, remaining: findUnused(files), linesBefore: countLines(CORPUS), linesAfter: countLines(files) });
  }
  const file = p === "/" ? "index.html" : p.slice(1);
  const full = join(PUBLIC, file);
  if (!file.includes("..") && existsSync(full)) return send(res, 200, readFileSync(full, "utf8"), TYPES[extname(full)] ?? "text/plain");
  send(res, 404, { error: "not found" });
}

createServer((req, res) => {
  route(req, res).catch((e) => send(res, 500, { error: String(e instanceof Error ? e.message : e) }));
}).listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
