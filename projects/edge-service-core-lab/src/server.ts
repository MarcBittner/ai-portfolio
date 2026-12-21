import { createServer } from "node:http";
import { createApp, DEMO_KEYS, PLAN_LIMIT } from "./app.ts";
import { runConformance } from "./conformance.ts";
import { simulateFleet } from "./limiter.ts";
import { budgetReport, budgetSeconds, burnRate, pageNow, type Incident } from "./slo.ts";
import { page } from "./ui.ts";

const app = createApp({ clock: () => Date.now() });
const started = Date.now();
const counters = { requests: 0, status: {} as Record<string, number> };
const keys = { free: DEMO_KEYS[0]!.key, pro: DEMO_KEYS[1]!.key };

const send = (res: import("node:http").ServerResponse, status: number, body: unknown, type = "application/json", headers: Record<string, string> = {}) => {
  res.writeHead(status, { "content-type": type, "cache-control": "no-store", ...headers });
  res.end(typeof body === "string" ? body : JSON.stringify(body));
};

const readJson = async (req: import("node:http").IncomingMessage) => {
  let s = "";
  for await (const c of req) {
    s += c;
    if (s.length > 20000) break;
  }
  try {
    return JSON.parse(s || "{}") as Record<string, unknown>;
  } catch {
    return {};
  }
};

const record = (status: number) => {
  counters.requests++;
  counters.status[status] = (counters.status[status] ?? 0) + 1;
};

createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true, uptimeSec: Math.round((Date.now() - started) / 1000) });
    if (url.pathname === "/") return send(res, 200, page(DEMO_KEYS, PLAN_LIMIT), "text/html; charset=utf-8");
    if (url.pathname === "/v1/geocode" || url.pathname === "/v1/export") {
      const r = await app.call(req.method ?? "GET", url.pathname, req.headers["x-api-key"] as string | undefined, url.search.slice(1));
      record(r.status);
      return send(res, r.status, r.body, "application/json", r.headers);
    }
    if (url.pathname === "/api/call" && req.method === "POST") {
      const b = await readJson(req);
      const r = await app.call(String(b.method ?? "GET"), String(b.path ?? "/v1/geocode"), b.key ? String(b.key) : undefined, String(b.query ?? ""));
      record(r.status);
      return send(res, 200, { status: r.status, headers: r.headers, body: r.body, trace: r.trace });
    }
    if (url.pathname === "/api/burst" && req.method === "POST") {
      const b = await readJson(req);
      const n = Math.min(Math.max(Number(b.count) || 20, 1), 200);
      const rs = await Promise.all(Array.from({ length: n }, (_, i) => app.call("GET", "/v1/geocode", String(b.key), `q=burst-${i % 3}`)));
      const by: Record<string, number> = {};
      const nodes: Record<string, number> = {};
      for (const r of rs) {
        record(r.status);
        by[r.status] = (by[r.status] ?? 0) + 1;
        const node = r.headers["X-Served-By"];
        if (node) nodes[node] = (nodes[node] ?? 0) + 1;
      }
      return send(res, 200, { sent: n, byStatus: by, byNode: nodes, upstreamCalls: app.upstream.calls, cache: app.cache.stats });
    }
    if (url.pathname === "/api/fleet") {
      const nodes = Math.min(Math.max(Number(url.searchParams.get("nodes")) || 4, 1), 16);
      const limit = Math.min(Math.max(Number(url.searchParams.get("limit")) || 100, 1), 1000);
      const offered = limit * 3;
      return send(res, 200, {
        perNode: simulateFleet({ nodes, offered, limit, mode: "per-node" }),
        shared: simulateFleet({ nodes, offered, limit, mode: "shared" }),
      });
    }
    if (url.pathname === "/api/conformance") {
      const checks = await runConformance(() => createApp({ clock: () => Date.now(), upstreamMs: 5 }), keys);
      return send(res, 200, { passed: checks.filter((c) => c.pass).length, total: checks.length, checks });
    }
    if (url.pathname === "/api/upstream" && req.method === "POST") {
      const b = await readJson(req);
      app.setUpstreamDown(Boolean(b.down));
      return send(res, 200, { upstreamDown: Boolean(b.down) });
    }
    if (url.pathname === "/api/slo" && req.method === "POST") {
      const b = await readJson(req);
      const incidents = (Array.isArray(b.incidents) ? b.incidents : []).slice(0, 20).map((i: Record<string, unknown>) => ({
        name: String(i.name ?? "incident").slice(0, 60),
        minutes: Math.max(0, Number(i.minutes) || 0),
        severity: Math.min(1, Math.max(0, Number(i.severity) || 0)),
      })) as Incident[];
      const e5 = Number(b.err5m) || 0;
      const e1 = Number(b.err1h) || 0;
      return send(res, 200, {
        budgetSecPerMonth: budgetSeconds(),
        report: budgetReport(incidents),
        burn: { rate5m: burnRate(e5), rate1h: burnRate(e1), page: pageNow(e5, e1) },
      });
    }
    if (url.pathname === "/metrics") {
      const lines = [`edge_requests_total ${counters.requests}`, `edge_upstream_calls_total ${app.upstream.calls}`, `edge_cache_hits_total ${app.cache.stats.hits}`];
      for (const [s, n] of Object.entries(counters.status)) lines.push(`edge_responses_total{status="${s}"} ${n}`);
      return send(res, 200, lines.join("\n") + "\n", "text/plain");
    }
    send(res, 404, { error: "not found" });
  } catch (e) {
    send(res, 500, { error: (e as Error).message });
  }
}).listen(Number(process.env.PORT ?? 8080), () => console.log("edge-service-core-lab listening"));
