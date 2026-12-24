import { randomBytes } from "node:crypto";
import { performance } from "node:perf_hooks";
import Fastify from "fastify";
import pg from "pg";
import { Counter, Gauge, Histogram, Registry } from "@prometheus-io/client";
import { pool as connect } from "../db.ts";
import { PgStore } from "../platform/pgstore.ts";
import { Directory, Refused } from "./directory.ts";
import { goBack, type Refusal } from "./goback.ts";
import { handleCall, warmUp } from "./handle.ts";
import { Outbox, type Report } from "./outbox.ts";
import { tracing } from "./trace.ts";

export interface GatewayOptions { name: string; databaseUrl: string; controlUrl: string; internalToken: string; maxKept?: number; flushMs?: number; beatMs?: number }
export const DECIDE_TARGET_MS = 5;

export async function createGateway(o: GatewayOptions) {
  const pool = connect(o.databaseUrl, 4), store = new PgStore(pool), directory = new Directory(pool), traces = tracing(`gateway ${o.name}`);
  const boot = randomBytes(6).toString("hex");
  const streams = new Map<string, { box: Outbox; lastSent: number; lastUsed: number; sending: Promise<void> | null }>();
  const stream = (org: string) => {
    let s = streams.get(org);
    if (!s) streams.set(org, (s = { box: new Outbox(o.maxKept ?? 200), lastSent: 0, lastUsed: Date.now(), sending: null }));
    return s;
  };

  const registry = new Registry();
  const decideTime = new Histogram({ name: "narrow_decide_seconds", help: "Time to check the token, work out the permissions and decide", labelNames: ["gateway"], buckets: [0.0005, 0.001, 0.002, 0.005, 0.01, 0.05, 0.25], registers: [registry] });
  const calls = new Counter({ name: "narrow_calls_total", help: "Calls handled", labelNames: ["gateway", "outcome"], registers: [registry] });
  const unexpected = new Counter({ name: "narrow_unexpected_refusals_total", help: "Refusals of a narrowed key that the old key would have allowed", labelNames: ["gateway"], registers: [registry] });
  new Gauge({ name: "narrow_process_memory_bytes", help: "Resident memory", labelNames: ["process"], registers: [registry], collect() { this.set({ process: `gateway ${o.name}` }, process.memoryUsage.rss()); } });
  const times = new Float32Array(4000), stats = { total: 0, slow: 0, narrowed: 0, unexpected: 0, seconds: new Map<number, number>() };
  const measure = (ms: number) => {
    times[stats.total++ % times.length] = ms;
    if (ms >= DECIDE_TARGET_MS) stats.slow++;
    decideTime.observe({ gateway: o.name }, ms / 1000);
    const s = Math.floor(Date.now() / 1000);
    stats.seconds.set(s, (stats.seconds.get(s) ?? 0) + 1);
    if (stats.seconds.size > 15) stats.seconds.delete(stats.seconds.keys().next().value!);
  };

  const send = (org: string): Promise<void> => {
    const s = stream(org);
    return (s.sending ??= (async () => {
      do {
        if (s.box.paused) return;
        const report: Report = { gateway: o.name, boot, org, ...s.box.next() };
        const r = await fetch(`${o.controlUrl}/internal/reports`, { method: "POST", headers: { "content-type": "application/json", "x-internal": o.internalToken }, body: JSON.stringify(report), signal: AbortSignal.timeout(5000) });
        if (r.status === 410) { streams.delete(org); return; }
        if (!r.ok) throw new Error(`control answered ${r.status}`);
        s.box.done(report.batches.map((b) => b.no), report.lost.map((l) => l.no));
        s.lastSent = Date.now();
      } while (s.box.waiting > 0);
    })().finally(() => { s.sending = null; }));
  };

  const app = Fastify({ bodyLimit: 256 * 1024 });
  app.get("/health", async () => ({ ok: true }));

  app.post("/graphql", async (req, reply) => {
    const trace = traces.start(), started = performance.now();
    let who;
    try { who = await trace.span("check the token", () => directory.who(req.headers)); } catch (e) {
      const refused = e instanceof Refused ? e : new Refused("UNAVAILABLE", "The keys cannot be read now.");
      calls.inc({ gateway: o.name, outcome: "unauthenticated" });
      trace.end({ code: refused.code });
      return reply.code(refused.code === "UNAVAILABLE" ? 503 : 401).send({ errors: [{ message: refused.message, extensions: { code: refused.code } }] });
    }
    const checkedMs = performance.now() - started;
    const body = (req.body ?? {}) as { query?: unknown; variables?: Record<string, unknown>; operationName?: string };
    const s = stream(who.org); s.lastUsed = Date.now();
    const agent = String(req.headers["user-agent"] ?? "unknown").slice(0, 80);
    let result;
    try {
      result = await handleCall({
        credential: who, query: typeof body.query === "string" ? body.query : "", variables: body.variables ?? {}, operationName: body.operationName,
        agent, now: Date.now(), listAgeMs: directory.listAgeMs(), span: trace.span,
      }, store);
    } catch (e) {
      console.error(`gateway ${o.name}: ${(e as Error).message}`);
      trace.end({ code: "FAILED" });
      return reply.code(500).send({ errors: [{ message: "The operation failed. Nothing was changed.", extensions: { code: "FAILED" } }] });
    }
    let back = "";
    if (result.record) {
      const decideMs = checkedMs + result.record.decideUs / 1000;
      result.record.decideUs = Math.round(decideMs * 1000);
      measure(decideMs);
      s.box.add(result.record);
      const isRefused = result.record.refused.length > 0;
      calls.inc({ gateway: o.name, outcome: isRefused ? "refused" : "allowed" });
      if (who.state === "narrowed") {
        if (!who.practice) stats.narrowed++;
        if (isRefused) {
          const at = Date.now();
          const refusals = result.record.refused.map((pair): Refusal => {
            const e = result.body.errors?.find((x) => x.extensions?.action === pair[0] && x.extensions?.resource === pair[1]);
            return { pair, path: e?.path, line: (e?.extensions?.line as number | undefined) ?? e?.locations?.[0]?.line };
          });
          back = await trace.span("go back", () => goBack(pool, who, o.name, result.record!, refusals, at)).catch((e) => { console.error(`gateway ${o.name}: going back failed: ${e.message}`); return ""; });
          if (back === "went back") {
            if (!who.practice) { stats.unexpected++; unexpected.inc({ gateway: o.name }); }
            await directory.changed(who.keyId);
          }
        }
      }
    }
    trace.end({ org: who.org, key: who.keyName, agent, operation: result.record?.shape.operation ?? "", status: result.status, refused: result.record?.refused.length ?? 0, via: who.via });
    return reply.code(result.status).header("x-key-state", back || who.state).header("x-trace-id", trace.id).send(result.body);
  });

  app.register(async (inner) => {
    inner.addHook("onRequest", async (req, reply) => { if (req.headers["x-internal"] !== o.internalToken) return reply.code(404).send({ error: "not found" }); });
    inner.get<{ Querystring: { org: string } }>("/position", async (req) => {
      if (!streams.has(req.query.org)) directory.loadAll(req.query.org).catch(() => {});
      const { handled, paused } = stream(req.query.org).box;
      return { boot, handled, paused };
    });
    inner.post<{ Body: { org: string } }>("/flush", async (req) => {
      const handled = stream(req.body.org).box.handled;
      await send(req.body.org).catch(() => {});
      return { boot, handled };
    });
    inner.post<{ Body: { org: string; paused: boolean } }>("/pause", async (req) => {
      const s = stream(req.body.org);
      s.box.paused = req.body.paused;
      if (!s.box.paused) await send(req.body.org).catch(() => {});
      return { waiting: s.box.waiting };
    });
    inner.get<{ Querystring: { org: string } }>("/traces", async (req) => traces.recent(req.query.org));
    inner.get<{ Querystring: { key: string } }>("/applied", async (req) => directory.applied.get(req.query.key) ?? null);
    inner.get("/stats", async () => {
      const t = [...times.slice(0, Math.min(stats.total, times.length))].sort((a, b) => a - b), now = Math.floor(Date.now() / 1000);
      let recent = 0;
      for (const [s, n] of stats.seconds) if (s < now && s >= now - 10) recent += n;
      return {
        gateway: o.name, calls: stats.total, slow: stats.slow, narrowed: stats.narrowed, unexpected: stats.unexpected, perSecond: recent / 10,
        p50: t.length ? t[Math.floor(t.length * 0.5)] : null, p99: t.length ? t[Math.floor(t.length * 0.99)] : null,
        memoryMb: Math.round(process.memoryUsage.rss() / 1048576), listAgeMs: Math.round(Math.min(directory.listAgeMs(), 1e9)),
      };
    });
    inner.get("/metrics.json", async () => registry.getMetricsAsJSON());
  }, { prefix: "/internal" });
  app.get("/metrics", async (_req, reply) => reply.type("text/plain").send(await registry.metrics()));

  let listener: pg.Client | null = null, stopped = false;
  const listen = async () => {
    const c = new pg.Client({ connectionString: o.databaseUrl });
    const again = () => { if (listener === c) listener = null; if (!stopped) setTimeout(() => { if (!listener && !stopped) listen().catch(() => {}); }, 1000); };
    c.on("error", () => {}); c.on("end", again);
    c.on("notification", (m) => { if (m.payload) directory.changed(m.payload).catch(() => {}); });
    await c.connect(); await c.query("listen key_changed");
    listener = c;
  };
  warmUp([
    `query A { graph(id: "shop") { ...G } graphs { environments { usage { requests } } } node(ref: "part:shop/prod/orders") { document } } fragment G on Graph { environment(name: "prod") { usage { requests } parts { schema } } }`,
    `mutation B { a: publishPart(graph: "shop", part: "orders", schema: "x") { version } b: publishParts(graph: "shop", environments: ["prod"], parts: [{ part: "orders", schema: "x" }]) { version } }`,
  ]);
  await listen(); await directory.poll();
  const timers = [
    setInterval(() => directory.poll().catch(() => {}), 2000),
    setInterval(() => {
      const now = Date.now();
      for (const [org, s] of streams) {
        if (now - s.lastUsed > 2 * 3_600_000) { streams.delete(org); continue; }
        if (!s.box.paused && (s.box.hasNews || (s.box.handled > 0 && now - s.lastSent > (o.beatMs ?? 5000)))) send(org).catch(() => {});
      }
    }, o.flushMs ?? 1000),
  ];
  return {
    app, directory, pool, boot,
    async stop() {
      stopped = true; timers.forEach(clearInterval);
      await app.close();
      await Promise.all([...streams.keys()].map((org) => send(org).then(() => fetch(`${o.controlUrl}/internal/reports`, {
        method: "POST", headers: { "content-type": "application/json", "x-internal": o.internalToken }, signal: AbortSignal.timeout(1000),
        body: JSON.stringify({ gateway: o.name, boot, org, handled: stream(org).box.handled, batches: [], lost: [], closed: true } satisfies Report),
      })).catch(() => {})));
      await listener?.end().catch(() => {});
      await pool.end();
    },
  };
}
