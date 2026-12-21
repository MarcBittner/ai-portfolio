import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { pathToFileURL } from "node:url";
import type { IncomingMessage, Server, ServerResponse } from "node:http";
import { CHECKLIST, MIGRATIONS, STATUSES, openDb, seed } from "./db.ts";
import type { Db, Status } from "./db.ts";
import { ApiError, Bucket, Metrics, int, need, oneOf, roleOf, str } from "./http.ts";
import type { Role } from "./http.ts";
import { NEXT, canMove, missingFor } from "./rules.ts";

const PUBLIC = new URL("../public/", import.meta.url);
const MAX_BODY = 8_192;
const started = Date.now();

export interface AppOptions {
  burst?: number;
  perSec?: number;
}

type SiteRow = { id: number; name: string; region: string; kind: string; status: Status; capacity_per_day: number; version: number };

export async function createApp(opts: AppOptions = {}): Promise<Server & { db: Db }> {
  const db = await openDb();
  const bucket = new Bucket(opts.burst ?? 120, opts.perSec ?? 20);
  const metrics = new Metrics();

  async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
    const chunks: Buffer[] = [];
    let size = 0;
    for await (const c of req) {
      size += c.length;
      if (size > MAX_BODY) throw new ApiError(413, "too_large", "Request body over 8 KB");
      chunks.push(c);
    }
    const text = Buffer.concat(chunks).toString("utf8");
    if (!text) return {};
    try {
      const v = JSON.parse(text);
      if (v && typeof v === "object" && !Array.isArray(v)) return v as Record<string, unknown>;
    } catch {}
    throw new ApiError(400, "invalid_json", "Body must be a JSON object");
  }

  const header = (req: IncomingMessage, name: string): string | undefined => {
    const h = req.headers[name];
    return Array.isArray(h) ? h[0] : h;
  };

  function ifMatch(req: IncomingMessage): number {
    const raw = header(req, "if-match");
    if (!raw) throw new ApiError(428, "precondition_required", "Send If-Match with the site version you last read");
    const n = Number(raw.replace(/"/g, ""));
    if (!Number.isInteger(n) || n < 1) throw new ApiError(400, "invalid", "If-Match must be the integer site version");
    return n;
  }

  async function checklistOf(id: number): Promise<Record<string, boolean>> {
    const r = await db.query<{ item: string; done: boolean }>("select item, done from site_checklist where site_id = $1", [id]);
    return Object.fromEntries(CHECKLIST.map((i) => [i, r.rows.find((x) => x.item === i)?.done ?? false]));
  }

  async function audit(actor: Role, action: string, siteId: number | null, detail: object) {
    await db.query("insert into audit_log (actor, action, site_id, detail) values ($1,$2,$3,$4)", [actor, action, siteId, JSON.stringify(detail)]);
  }

  async function loadSite(id: number): Promise<SiteRow> {
    const r = await db.query<SiteRow>("select id, name, region, kind, status, capacity_per_day, version from sites where id = $1", [id]);
    if (!r.rows[0]) throw new ApiError(404, "not_found", `No site ${id}`);
    return r.rows[0];
  }

  async function stale(id: number): Promise<never> {
    const cur = await loadSite(id);
    throw new ApiError(409, "version_conflict", "Someone changed this site since you read it", { current_version: cur.version, status: cur.status });
  }

  async function listSites(url: URL) {
    const limit = url.searchParams.has("limit") ? int(url.searchParams.get("limit"), "limit", 1, 50) : 10;
    const cursor = url.searchParams.has("cursor") ? int(url.searchParams.get("cursor"), "cursor", 0, 1_000_000) : 0;
    const status = url.searchParams.get("status");
    if (status) oneOf(status, "status", STATUSES);
    const r = await db.query<SiteRow>(
      `select id, name, region, kind, status, capacity_per_day, version from sites
       where id > $1 and ($2::text is null or status = $2) order by id limit $3`,
      [cursor, status, limit + 1],
    );
    const page = r.rows.slice(0, limit);
    const items = [];
    for (const s of page) items.push({ ...s, checklist: await checklistOf(s.id) });
    return { items, next_cursor: r.rows.length > limit ? page[page.length - 1].id : null };
  }

  async function siteDetail(id: number) {
    const s = await loadSite(id);
    const load = await db.query<{ day: string; booked: number }>(
      "select to_char(day,'YYYY-MM-DD') as day, count(*)::int as booked from visits where site_id = $1 and day >= current_date group by day order by day",
      [id],
    );
    return { ...s, checklist: await checklistOf(id), load: load.rows };
  }

  async function transition(req: IncomingMessage, id: number, role: Role) {
    need(role, "coordinator");
    const version = ifMatch(req);
    const to = oneOf((await body(req)).to, "to", STATUSES);
    const site = await loadSite(id);
    if (site.version !== version) await stale(id);
    if (!canMove(site.status, to)) throw new ApiError(422, "illegal_transition", `A ${site.status} site cannot go to ${to}`, { allowed: NEXT[site.status] });
    const missing = missingFor(to, new Set(Object.entries(await checklistOf(id)).filter(([, d]) => d).map(([k]) => k)));
    if (missing.length) throw new ApiError(422, "checklist_incomplete", `Cannot move to ${to}: ${missing.join(", ")} not done`, { missing });
    const r = await db.query("update sites set status = $1, version = version + 1 where id = $2 and version = $3", [to, id, version]);
    if (!r.affectedRows) await stale(id);
    await audit(role, "site.transition", id, { from: site.status, to });
    return siteDetail(id);
  }

  async function setChecklist(req: IncomingMessage, id: number, role: Role) {
    need(role, "coordinator");
    const version = ifMatch(req);
    const b = await body(req);
    const item = oneOf(b.item, "item", CHECKLIST);
    if (typeof b.done !== "boolean") throw new ApiError(400, "invalid", "done must be true or false");
    const site = await loadSite(id);
    if (site.version !== version) await stale(id);
    const r = await db.query("update sites set version = version + 1 where id = $1 and version = $2", [id, version]);
    if (!r.affectedRows) await stale(id);
    await db.query("update site_checklist set done = $1 where site_id = $2 and item = $3", [b.done, id, item]);
    await audit(role, "site.checklist", id, { item, done: b.done });
    return siteDetail(id);
  }

  async function book(req: IncomingMessage, role: Role) {
    need(role, "coordinator");
    const key = header(req, "idempotency-key");
    if (!key || key.length > 80) throw new ApiError(400, "invalid", "Send an Idempotency-Key header (up to 80 characters)");
    const b = await body(req);
    const siteId = int(b.site_id, "site_id", 1, 1_000_000);
    const ref = str(b.participant_ref, "participant_ref", 40);
    const day = str(b.day, "day", 10);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) throw new ApiError(400, "invalid", "day must be YYYY-MM-DD");
    const ms = Date.parse(day + "T00:00:00Z");
    const today = Date.parse(new Date().toISOString().slice(0, 10) + "T00:00:00Z");
    if (Number.isNaN(ms) || ms < today || ms > today + 13 * 86_400_000) throw new ApiError(400, "invalid", "day must be within the next 14 days");

    return db.transaction(async (tx) => {
      const prior = await tx.query<{ id: number; site_id: number; participant_ref: string; day: string }>(
        "select id, site_id, participant_ref, to_char(day,'YYYY-MM-DD') as day from visits where idem_key = $1",
        [key],
      );
      if (prior.rows[0]) {
        const p = prior.rows[0];
        if (p.site_id !== siteId || p.participant_ref !== ref || p.day !== day) {
          throw new ApiError(422, "idempotency_key_reused", "That Idempotency-Key was used for a different booking");
        }
        return { status: 200, visit: { ...p }, replayed: true };
      }
      const s = await tx.query<SiteRow>("select id, status, capacity_per_day from sites where id = $1 for update", [siteId]);
      if (!s.rows[0]) throw new ApiError(404, "not_found", `No site ${siteId}`);
      if (s.rows[0].status !== "active") throw new ApiError(422, "site_not_active", `Site is ${s.rows[0].status}; only active sites take visits`);
      const n = await tx.query<{ n: number }>("select count(*)::int as n from visits where site_id = $1 and day = $2", [siteId, day]);
      if (n.rows[0].n >= s.rows[0].capacity_per_day) throw new ApiError(409, "day_full", `Site is full on ${day} (${s.rows[0].capacity_per_day} visits)`);
      const ins = await tx.query<{ id: number }>(
        "insert into visits (site_id, day, participant_ref, idem_key) values ($1,$2,$3,$4) returning id",
        [siteId, day, ref, key],
      );
      await tx.query("insert into audit_log (actor, action, site_id, detail) values ($1,$2,$3,$4)", [role, "visit.book", siteId, JSON.stringify({ day, participant_ref: ref })]);
      return { status: 201, visit: { id: ins.rows[0].id, site_id: siteId, participant_ref: ref, day }, replayed: false };
    });
  }

  async function ops() {
    const ping = performance.now();
    await db.query("select 1");
    const counts = await db.query<{ status: string; n: number }>("select status, count(*)::int as n from sites group by status order by status");
    const applied = await db.query<{ version: number; name: string }>("select version, name from schema_migrations order by version");
    return {
      version: process.env.GIT_SHA ?? "dev",
      uptime_s: Math.round((Date.now() - started) / 1000),
      db: { ok: true, ping_ms: Math.round((performance.now() - ping) * 100) / 100, migrations_applied: applied.rows, migrations_known: MIGRATIONS.length },
      sites_by_status: counts.rows,
      routes: metrics.snapshot(),
    };
  }

  const send = (res: ServerResponse, status: number, payload: unknown, extra: Record<string, string> = {}) => {
    res.writeHead(status, { "content-type": "application/json", ...extra });
    res.end(JSON.stringify(payload));
  };

  async function file(res: ServerResponse, name: string, type: string) {
    try {
      const data = await readFile(new URL(name, PUBLIC));
      res.writeHead(200, { "content-type": type });
      res.end(data);
    } catch {
      throw new ApiError(404, "not_found", "Not found");
    }
  }

  async function route(req: IncomingMessage, res: ServerResponse): Promise<string> {
    const url = new URL(req.url ?? "/", "http://x");
    const p = url.pathname;
    const m = req.method ?? "GET";
    if (m === "GET" && p === "/") {
      await file(res, "index.html", "text/html; charset=utf-8");
      return "GET /";
    }
    if (m === "GET" && p === "/app.js") {
      await file(res, "app.js", "text/javascript; charset=utf-8");
      return "GET /app.js";
    }
    if (m === "GET" && p === "/health") {
      send(res, 200, { ok: true });
      return "GET /health";
    }
    if (m === "GET" && p === "/ready") {
      await db.query("select 1");
      send(res, 200, { ready: true });
      return "GET /ready";
    }

    const fwd = (header(req, "x-forwarded-for") ?? "").split(",")[0].trim();
    if (!bucket.take(fwd || req.socket.remoteAddress || "?")) throw new ApiError(429, "rate_limited", "Too many requests; slow down");

    if (!p.startsWith("/api/")) throw new ApiError(404, "not_found", "Not found");
    const role = roleOf(header(req, "authorization"));
    let x: RegExpExecArray | null;

    if (m === "GET" && p === "/api/sites") {

      send(res, 200, await listSites(url));

      return "GET /api/sites";

    }
    if ((x = /^\/api\/sites\/(\d+)$/.exec(p)) && m === "GET") {
      send(res, 200, await siteDetail(Number(x[1])));
      return "GET /api/sites/:id";
    }
    if ((x = /^\/api\/sites\/(\d+)\/transition$/.exec(p)) && m === "POST") {
      const out = await transition(req, Number(x[1]), role);
      send(res, 200, out, { etag: `"${out.version}"` });
      return "POST /api/sites/:id/transition";
    }
    if ((x = /^\/api\/sites\/(\d+)\/checklist$/.exec(p)) && m === "POST") {
      const out = await setChecklist(req, Number(x[1]), role);
      send(res, 200, out, { etag: `"${out.version}"` });
      return "POST /api/sites/:id/checklist";
    }
    if (m === "POST" && p === "/api/visits") {
      const out = await book(req, role);
      send(res, out.status, { visit: out.visit, replayed: out.replayed });
      return "POST /api/visits";
    }
    if (m === "GET" && p === "/api/audit") {
      const limit = url.searchParams.has("limit") ? int(url.searchParams.get("limit"), "limit", 1, 100) : 20;
      const r = await db.query("select id, at, actor, action, site_id, detail from audit_log order by id desc limit $1", [limit]);
      send(res, 200, { items: r.rows });
      return "GET /api/audit";
    }
    if (m === "GET" && p === "/api/ops") {
      send(res, 200, await ops());
      return "GET /api/ops";
    }
    if (m === "POST" && p === "/api/reset") {
      need(role, "coordinator");
      await seed(db);
      send(res, 200, { ok: true });
      return "POST /api/reset";
    }
    throw new ApiError(404, "not_found", "Not found");
  }

  const server = createServer(async (req, res) => {
    const t0 = performance.now();
    res.setHeader("x-content-type-options", "nosniff");
    res.setHeader("x-frame-options", "DENY");
    res.setHeader("referrer-policy", "no-referrer");
    res.setHeader("content-security-policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:");
    let label = `${req.method} ?`;
    let status = 200;
    try {
      label = await route(req, res);
    } catch (e) {
      const err = e instanceof ApiError ? e : new ApiError(500, "internal", "Internal error");
      if (!(e instanceof ApiError)) console.error(JSON.stringify({ level: "error", msg: String(e) }));
      status = err.status;
      if (!res.headersSent) send(res, err.status, { error: { code: err.code, message: err.message, details: err.details } });
    }
    const ms = performance.now() - t0;
    if (label.startsWith("GET /api") || label.startsWith("POST /api")) metrics.record(label, ms);
    console.log(JSON.stringify({ level: "info", method: req.method, path: (req.url ?? "").split("?")[0], status: res.statusCode || status, ms: Math.round(ms * 10) / 10 }));
  });
  server.on("close", () => void db.end());
  return Object.assign(server, { db });
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const server = await createApp();
  const port = Number(process.env.PORT ?? 8080);
  server.listen(port, () => console.log(JSON.stringify({ level: "info", msg: `listening on ${port}` })));
}
