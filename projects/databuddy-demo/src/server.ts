import { Elysia } from "elysia";
import { seed } from "./seed.ts";
import { sqlite } from "./db.ts";
import { clock, advance, getFlag, resetDemo, setFlag, MAX_ADVANCE } from "./state.ts";
import { investigate, series, METRICS, type Metric } from "./detect.ts";
import { collect, resetLoad, flushNow, queueDepth, stats, LIMIT, visitorId, loadVerify, dailySalt } from "./ingest.ts";
import { perf } from "./perf.ts";
import { record, routeStats, ringOf, SLOW_MS } from "./metrics.ts";
import { DAY, HOUR, LOAD_SITE_ID, NOW0, SITE_ID, SITES, fmtHour } from "./model.ts";

const t0 = performance.now();
seed();
const seedMs = Math.round(performance.now() - t0);

const outbox: { ts: number; channel: string; text: string }[] = [];
const started = new Map<Request, number>();
const CSP = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'";
const SEC = { "content-security-policy": CSP, "x-content-type-options": "nosniff", "referrer-policy": "no-referrer" };
const DIST = new URL("../dist/", import.meta.url).pathname;
const PUB = new URL("../public/", import.meta.url).pathname;

function routeLabel(path: string) { return path.startsWith("/api/") || path === "/health" ? path : "static"; }

export const app = new Elysia()
  .onRequest(({ request }) => { started.set(request, performance.now()); })
  .onAfterResponse(({ request, path, set }) => {
    const s = started.get(request);
    started.delete(request);
    if (s === undefined) return;
    const ms = performance.now() - s;
    const label = routeLabel(path);
    record(label, ms);
    if (Number(set.status) >= 500) stats.serverErrors++;
  })
  .onError(({ code, set }) => { set.status = code === "NOT_FOUND" ? 404 : 500; return { error: code === "NOT_FOUND" ? "not found" : "internal error" }; })
  .get("/health", () => ({ ok: true, events: (sqlite.query("SELECT COUNT(*) c FROM events").get() as { c: number }).c, seedMs }))
  .get("/api/meta", () => {
    const c = (sqlite.query("SELECT COUNT(*) c FROM events WHERE site=?").get(SITE_ID) as { c: number }).c;
    const rr = ["r_total", "r_country", "r_ref", "r_dev_rel"].reduce((a, t) => a + (sqlite.query(`SELECT COUNT(*) c FROM ${t} WHERE site=?`).get(SITE_ID) as { c: number }).c, 0);
    return { now: clock.now, nowLabel: fmtHour(clock.now), startLabel: fmtHour(NOW0 - 14 * DAY), events: c, rollupRows: rr, flag: getFlag(), site: SITES[0], advanceLeft: Math.floor((NOW0 + MAX_ADVANCE * HOUR - clock.now) / HOUR), seeded: clock.now === NOW0 };
  })
  .get("/api/series", ({ query }) => {
    const metric = (query.metric in METRICS ? query.metric : "signups") as Metric;
    const hours = Math.min(168, Math.max(24, Number(query.hours) || 72));
    const device = typeof query.device === "string" && query.device ? query.device : undefined;
    const to = clock.now, from = to - hours * HOUR;
    return { metric, label: METRICS[metric].label, unit: METRICS[metric].unit, device: device ?? null, points: series(metric, from, to, device).map((p) => ({ ...p, label: fmtHour(p.hour) })), deploys: sqlite.query("SELECT ts, release, note FROM deploys WHERE ts>=? ORDER BY ts").all(from) };
  })
  .get("/api/investigate", () => investigate())
  .post("/api/slack/post", () => {
    const inv = investigate();
    if (!inv.incident) return new Response(JSON.stringify({ error: "no incident to post" }), { status: 409 });
    const m = { ts: clock.now, channel: "#alerts-lumen", text: inv.incident.slack };
    outbox.push(m);
    if (outbox.length > 20) outbox.shift();
    return m;
  })
  .get("/api/slack", () => outbox)
  .post("/api/flags/apply", ({ body, set }) => {
    const b = body as { action?: string; device?: string };
    const f = getFlag();
    if (b?.action === "exclude" && typeof b.device === "string") { setFlag(f.on, [...new Set([...f.excludeDevices, b.device])]); return getFlag(); }
    if (b?.action === "restore") { setFlag(true, []); return getFlag(); }
    set.status = 400;
    return { error: "action must be exclude (with device) or restore" };
  })
  .post("/api/sim/advance", ({ body }) => {
    const h = Math.min(12, Math.max(1, Number((body as any)?.hours) || 1));
    const n = advance(h);
    return { advanced: n, now: clock.now, nowLabel: fmtHour(clock.now) };
  })
  .post("/api/sim/reset", () => { resetDemo(); resetLoad(); return { ok: true, now: clock.now }; })
  .post("/api/collect", ({ body, request, server, set }) => {
    const h = request.headers;
    const ip = h.get("x-demo-ip") || h.get("x-forwarded-for")?.split(",")[0].trim() || server?.requestIP(request)?.address || "0.0.0.0";
    const ctx = { ip, ua: h.get("x-demo-ua") || h.get("user-agent") || "", dnt: h.get("dnt") === "1" || h.get("sec-gpc") === "1" || h.get("x-demo-dnt") === "1" };
    const res = collect(body, ctx);
    set.status = res.status;
    for (const [k, v] of Object.entries(res.headers ?? {})) set.headers[k] = v;
    return res.body;
  })
  .get("/api/event", ({ query, set }) => {
    flushNow();
    const row = sqlite.query("SELECT * FROM events WHERE site=? AND id=?").get(SITES.find((s) => s.key === query.key)?.id ?? 0, String(query.id ?? ""));
    if (!row) { set.status = 404; return { error: "no stored event with that id" }; }
    return row;
  })
  .get("/api/ingest/stats", () => {
    const ring = ringOf("/api/collect");
    const total = ring?.count ?? 0;
    const good = total - (ring?.slow ?? 0) - stats.serverErrors;
    return {
      ...stats, queueDepth: queueDepth(), limit: LIMIT,
      collect: { count: total, p50: ring ? +ring.q(0.5).toFixed(2) : 0, p95: ring ? +ring.q(0.95).toFixed(2) : 0, p99: ring ? +ring.q(0.99).toFixed(2) : 0 },
      slo: { objective: 0.99, thresholdMs: SLOW_MS, good: Math.max(0, good), total, sli: total ? Math.max(0, good) / total : 1, budgetTotal: Math.floor(total * 0.01), budgetUsed: total - Math.max(0, good) },
      routes: routeStats(),
    };
  })
  .post("/api/ingest/verify", ({ body }) => loadVerify(String((body as any)?.prefix ?? ""), Number((body as any)?.sent) || 0))
  .post("/api/privacy/derive", ({ body }) => {
    const b = body as { ip?: string; ua?: string; day?: string; site?: string };
    const day = /^\d{4}-\d{2}-\d{2}$/.test(b?.day ?? "") ? b.day! : "2026-12-11";
    const site = SITES.find((s) => s.key === b?.site)?.id ?? SITE_ID;
    const ts = Date.parse(day + "T12:00:00Z") / 1000;
    const r = visitorId({ site, ip: String(b?.ip ?? "203.0.113.77").slice(0, 45), ua: String(b?.ua ?? "").slice(0, 300), ts });
    return { ...r, day, saltPreview: dailySalt(day).slice(0, 8) + "…", stored: ["visitor id (16 hex)", "country", "device class", "path", "referrer host"], discarded: ["full IP address", "raw user agent", "cookies (none are set)", "fingerprint inputs"] };
  })
  .get("/api/perf", ({ query }) => perf([1, 7, 14].includes(Number(query.days)) ? Number(query.days) : 7))
  .get("/", () => new Response(Bun.file(PUB + "index.html"), { headers: { ...SEC, "content-type": "text/html; charset=utf-8" } }))
  .get("/style.css", () => new Response(Bun.file(PUB + "style.css"), { headers: { ...SEC, "content-type": "text/css; charset=utf-8", "cache-control": "no-cache" } }))
  .get("/app.js", () => new Response(Bun.file(DIST + "app.js"), { headers: { ...SEC, "content-type": "text/javascript; charset=utf-8", "cache-control": "no-cache" } }));

if (import.meta.main) {
  const port = Number(process.env.PORT ?? 8080);
  app.listen({ port, hostname: "0.0.0.0" });
  console.log(`databuddy-demo on :${port}, seeded in ${seedMs} ms`);
}
export { LOAD_SITE_ID };
