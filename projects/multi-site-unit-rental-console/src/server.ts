import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import type { IncomingMessage, Server, ServerResponse } from "node:http";
import { pathToFileURL } from "node:url";
import { TODAY, openDb } from "./db.ts";
import type { Db, SeedSize } from "./db.ts";
import { delinquent, hasIndex, setIndex } from "./incident.ts";
import type { Variant } from "./incident.ts";
import { SAMPLES, reviewPatch } from "./review.ts";
import { CURRENT_DAY, SPRINT_DAYS, addItem, forecast, listItems, setStatus } from "./sprint.ts";
import { occupancy, reserve, searchUnits } from "./units.ts";

const PUBLIC = new URL("../public/", import.meta.url);
const MAX_BODY = 32_768;

class ApiError extends Error {
  status: number;
  code: string;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

function intParam(v: string | null, name: string, min = 0, max = 1_000_000): number | undefined {
  if (v === null || v === "") return undefined;
  const n = Number(v);
  if (!Number.isInteger(n) || n < min || n > max) throw new ApiError(400, "bad_param", `${name} must be an integer from ${min} to ${max}`);
  return n;
}

async function readBody(req: IncomingMessage): Promise<Record<string, unknown>> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += c.length;
    if (size > MAX_BODY) throw new ApiError(413, "too_large", "Request body over 32 KB");
    chunks.push(c);
  }
  const text = Buffer.concat(chunks).toString("utf8");
  if (!text) return {};
  try {
    const v = JSON.parse(text);
    if (v && typeof v === "object" && !Array.isArray(v)) return v as Record<string, unknown>;
  } catch {}
  throw new ApiError(400, "bad_json", "Body must be a JSON object");
}

function send(res: ServerResponse, status: number, body: unknown): void {
  res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store", "x-content-type-options": "nosniff" });
  res.end(JSON.stringify(body));
}

export interface AppOptions {
  size?: SeedSize;
}

export function createApp(opts: AppOptions = {}): Server & { db: Db } {
  const db = openDb(opts.size);
  const log: { t: string; route: string; status: number; ms: number }[] = [];

  async function route(req: IncomingMessage, res: ServerResponse, url: URL): Promise<void> {
    const p = url.pathname;
    const q = url.searchParams;
    const m = req.method ?? "GET";
    if (p === "/health") return send(res, 200, { ok: true });
    if (p === "/api/facilities" && m === "GET") return send(res, 200, occupancy(db));
    if (p === "/api/units" && m === "GET") {
      const rent = intParam(q.get("maxRent"), "maxRent", 0, 100_000);
      const climate = q.get("climate");
      return send(res, 200, searchUnits(db, {
        facility: intParam(q.get("facility"), "facility", 1, 10_000),
        minSqft: intParam(q.get("minSqft"), "minSqft", 0, 10_000),
        maxRentCents: rent === undefined ? undefined : rent * 100,
        climate: climate === "1" ? true : climate === "0" ? false : undefined,
        after: intParam(q.get("after"), "after"),
        limit: intParam(q.get("limit"), "limit", 1, 100) ?? 12,
      }));
    }
    if (p === "/api/leases" && m === "POST") {
      const b = await readBody(req);
      const unitId = Number(b.unitId);
      const name = typeof b.tenantName === "string" ? b.tenantName.trim() : "";
      if (!Number.isInteger(unitId) || unitId < 1) throw new ApiError(400, "bad_unit", "unitId must be a positive integer");
      if (name.length < 2 || name.length > 80) throw new ApiError(400, "bad_name", "tenantName must be 2 to 80 characters");
      const r = reserve(db, unitId, name, TODAY);
      if (r.ok) return send(res, 201, { leaseId: r.leaseId });
      return send(res, r.code === "unit_taken" ? 409 : 404, { error: r.code });
    }
    if (p === "/api/incident" && m === "GET") {
      const variant = q.get("variant") === "joined" ? "joined" : "per_lease";
      const facility = intParam(q.get("facility"), "facility", 1, 10_000) ?? 1;
      return send(res, 200, delinquent(db, facility, variant as Variant));
    }
    if (p === "/api/incident/index" && m === "GET") return send(res, 200, { indexed: hasIndex(db) });
    if (p === "/api/incident/index" && m === "POST") {
      const b = await readBody(req);
      return send(res, 200, { indexed: setIndex(db, b.on === true) });
    }
    if (p === "/api/review/samples" && m === "GET") return send(res, 200, SAMPLES);
    if (p === "/api/review" && m === "POST") {
      const b = await readBody(req);
      if (typeof b.patch !== "string" || b.patch.length < 10) throw new ApiError(400, "bad_patch", "patch must be a unified diff string");
      const findings = reviewPatch(b.patch);
      return send(res, 200, { findings, verdict: findings.some((f) => f.severity === "block") ? "changes_requested" : "approve" });
    }
    if (p === "/api/sprint" && m === "GET") {
      const items = listItems(db);
      return send(res, 200, { items, day: CURRENT_DAY, length: SPRINT_DAYS, forecast: forecast(items) });
    }
    if (p === "/api/sprint/items" && m === "POST") {
      const b = await readBody(req);
      const title = typeof b.title === "string" ? b.title.trim() : "";
      const points = Number(b.points);
      if (title.length < 3 || title.length > 100) throw new ApiError(400, "bad_title", "title must be 3 to 100 characters");
      if (!Number.isInteger(points) || points < 1 || points > 13) throw new ApiError(400, "bad_points", "points must be 1 to 13");
      addItem(db, title, points);
      const items = listItems(db);
      return send(res, 201, { items, forecast: forecast(items) });
    }
    const st = /^\/api\/sprint\/items\/(\d+)$/.exec(p);
    if (st && m === "PATCH") {
      const b = await readBody(req);
      if (b.status !== "todo" && b.status !== "doing" && b.status !== "done") throw new ApiError(400, "bad_status", "status must be todo, doing or done");
      if (!setStatus(db, Number(st[1]), b.status)) throw new ApiError(404, "no_item", "No such sprint item");
      const items = listItems(db);
      return send(res, 200, { items, forecast: forecast(items) });
    }
    if (st && m === "DELETE") {
      if (db.prepare("DELETE FROM sprint_items WHERE id = ?").run(Number(st[1])).changes === 0) throw new ApiError(404, "no_item", "No such sprint item");
      const items = listItems(db);
      return send(res, 200, { items, forecast: forecast(items) });
    }
    if (m === "GET" && !p.startsWith("/api/")) {
      const file = p === "/" ? "index.html" : p.slice(1);
      if (!/^[\w.-]+$/.test(file)) throw new ApiError(404, "not_found", "Not found");
      try {
        const data = await readFile(new URL(file, PUBLIC));
        res.writeHead(200, { "content-type": file.endsWith(".js") ? "text/javascript" : "text/html; charset=utf-8", "x-content-type-options": "nosniff" });
        return void res.end(data);
      } catch {
        throw new ApiError(404, "not_found", "Not found");
      }
    }
    throw new ApiError(404, "not_found", "No such route");
  }

  const server = createServer(async (req, res) => {
    const t0 = performance.now();
    const url = new URL(req.url ?? "/", "http://x");
    try {
      await route(req, res, url);
    } catch (e) {
      if (e instanceof ApiError) send(res, e.status, { error: e.code, message: e.message });
      else {
        console.error(e);
        send(res, 500, { error: "internal" });
      }
    }
    if (url.pathname.startsWith("/api/")) {
      log.push({ t: new Date().toISOString(), route: `${req.method} ${url.pathname}`, status: res.statusCode, ms: Math.round(performance.now() - t0) });
      if (log.length > 50) log.shift();
    }
  }) as Server & { db: Db };
  server.db = db;
  return server;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const port = Number(process.env.PORT ?? 8080);
  createApp().listen(port, () => console.log(`listening on ${port}`));
}
