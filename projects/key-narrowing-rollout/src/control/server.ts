import { existsSync, readFileSync } from "node:fs";
import { extname, join, normalize } from "node:path";
import { readFile } from "node:fs/promises";
import Fastify, { type FastifyReply, type FastifyRequest } from "fastify";
import { AggregatorRegistry, Gauge, Registry } from "@prometheus-io/client";
import { analyseExport, CsvError, MAX_BYTES, type Mapping } from "../csv.ts";
import { pool as connect } from "../db.ts";
import { analyseKey, decided, openQuestions, type KeyAnalysis } from "../evidence.ts";
import { allowed, type Pair, type Universe } from "../grants.ts";
import type { Report } from "../gateway/outbox.ts";
import { DECIDE_TARGET_MS } from "../gateway/server.ts";
import { loadPlatform } from "../platform/pgstore.ts";
import { stoppedBy, type Stopped } from "../roles.ts";
import { secretFor } from "../tokens.ts";
import { KEYS, programs, SYNC_JOB, SYNC_JOB_CHANGED } from "../callers/programs.ts";
import { runAttacks } from "./attacks.ts";
import { collect } from "./collector.ts";
import { Live, type CallerState } from "./live.ts";
import { tokenService } from "./oauth.ts";
import { createOrg, loadHistory, removeOld } from "./orgs.ts";
import { answer, Conflict, keyRows, MIN_CALLS, MIN_WATCH_MS, narrow, revoke, watch, whyNot, type Answer, type KeyRow } from "./rollout.ts";

export interface ControlOptions { databaseUrl: string; gateways: Record<string, string>; internalToken: string; demoSecret: string; port: number; webDir?: string }
interface Known { analyses: Map<string, KeyAnalysis>; universe: Universe; stops: Stopped[] }
const MAX_ORGS = 300;
/** Of a thousand calls of narrowed keys, one may be refused although nobody expected it. */
export const REFUSAL_TARGET = 0.001;
export const SLOW_TARGET = 0.01;

export async function createControl(o: ControlOptions) {
  const pool = connect(o.databaseUrl, 6), names = Object.keys(o.gateways), urls = Object.values(o.gateways);
  const oauth = await tokenService(pool), live = new Live(pool, o.gateways, o.internalToken);
  const tokenUrl = `http://127.0.0.1:${o.port}/oauth/token`;
  await pool.query("update revocation_feed set published_at = now()");
  const { rows: [made] } = await pool.query("select value from meta where name = 'history calls'");
  const historyCalls = Number(made?.value ?? 0);

  const known = new Map<string, Known>();
  async function knowledge(org: string): Promise<Known> {
    let k = known.get(org);
    if (!k) {
      const [rows, platform] = await Promise.all([loadHistory(pool, org), loadPlatform(pool, org)]), universe = platform.universe();
      k = { universe, stops: stoppedBy(rows), analyses: new Map(KEYS.map((n) => [n, analyseKey(n, rows.filter((r) => r.key === n), universe)])) };
    }
    known.delete(org); known.set(org, k);
    if (known.size > 40) known.delete(known.keys().next().value!);
    return k;
  }

  const app = Fastify({ bodyLimit: 64 * 1024, trustProxy: true });
  app.setErrorHandler((e: Error & { statusCode?: number }, _req, reply) => {
    if (e instanceof Conflict) return reply.code(409).send({ error: e.message, reasons: e.reasons });
    const code = e.statusCode && e.statusCode < 500 ? e.statusCode : 500;
    if (code === 500) console.error(`control: ${e.stack}`);
    return reply.code(code).send({ error: code === 413 ? "The file is larger than 5 MB." : code === 500 ? "That failed here. Try again." : e.message });
  });
  app.addHook("onSend", async (_req, reply) => { reply.header("x-content-type-options", "nosniff"); });
  app.get("/health", async (_req, reply) => {
    try { await pool.query("select 1"); return { ok: true }; } catch { return reply.code(500).send({ ok: false }); }
  });

  // --- the visitor's organisation -------------------------------------------------------------
  const cookieOf = (req: FastifyRequest) => /(?:^|;\s*)org=([a-f0-9]{18})(?:;|$)/.exec(req.headers.cookie ?? "")?.[1];
  const fresh = async (req: FastifyRequest, reply: FastifyReply) => {
    if ((await pool.query("select count(*)::int as n from org")).rows[0].n >= MAX_ORGS) { reply.code(429); throw Object.assign(new Error("Too many visitors now. Try again in some minutes."), { statusCode: 429 }); }
    const org = await createOrg(pool, o.demoSecret);
    reply.header("set-cookie", `org=${org}; Path=/; HttpOnly; SameSite=Lax; Max-Age=7200${req.protocol === "https" ? "; Secure" : ""}`);
    return org;
  };
  const orgOf = async (req: FastifyRequest, reply: FastifyReply, make = false): Promise<string> => {
    const org = cookieOf(req);
    if (org && (await pool.query("update org set seen_at = now() where id = $1 and not practice", [org])).rowCount) return org;
    if (make) return fresh(req, reply);
    throw Object.assign(new Error("This organisation was removed. Load the page again."), { statusCode: 410 });
  };
  const keyOf = async (org: string, name: string): Promise<{ row: KeyRow; analysis: KeyAnalysis }> => {
    const analysis = (await knowledge(org)).analyses.get(name), [row] = await keyRows(pool, org, name);
    if (!analysis || !row) throw Object.assign(new Error("There is no such key."), { statusCode: 404 });
    return { row, analysis };
  };

  const stateOf = (k: KeyRow, a: KeyAnalysis) => (k.revokedAt ? "revoked" : k.state === "everything" ? (a.calls || k.liveCalls ? "can do everything" : "not used") : k.state);
  const list = (k: KeyRow, a: KeyAnalysis) => {
    const missed = a.later.refused;
    const know = k.revokedAt ? "Every gateway refuses it." : k.state === "narrowed" ? "Only the token's permissions count now." : k.state === "went back" ? "A call was refused that nobody expected. The old rights are back; a person has to narrow it again."
      : k.state === "watching" ? (!k.callsWatched ? "The new token decides next to the old key. No call watched yet." : k.wouldRefuse ? `The new token would have refused ${k.wouldRefuse} of ${k.callsWatched} calls.` : `${k.callsWatched} calls watched, none would be refused.`) : a.know;
    return { name: k.name, state: stateOf(k, a), couldDo: a.couldDo, did: a.did, didToday: a.didToday, lastUsed: k.liveLast ?? a.lastUsed, live: k.liveLast !== null, advice: a.advice, know, calls: a.calls, laterRefused: missed };
  };

  /** How long until both gateways had the old rights again. Asked once, then kept with the event. */
  async function finishBack(org: string, e: { id: string; key: string; detail: any }) {
    if (e.detail.everywhereAt) return e.detail;
    const at = await Promise.all(names.map((g) => live.ask<{ epoch: number; at: number }>(g, `applied?key=${org}.${e.key}`)));
    if (at.every((x) => x && x.epoch >= e.detail.epoch)) {
      e.detail.everywhereAt = Math.max(e.detail.backAt, ...at.filter((x) => x!.epoch === e.detail.epoch).map((x) => x!.at));
      await pool.query("update event set detail = $2 where id = $1", [e.id, e.detail]);
    }
    return e.detail;
  }
  async function events(org: string) {
    const { rows } = await pool.query("select id, at, key, kind, detail from event where org = $1 order by id desc limit 12", [org]);
    return Promise.all(rows.map(async (e) => ({ id: Number(e.id), at: e.at.getTime(), key: e.key, kind: e.kind, detail: e.kind === "went back" ? await finishBack(org, e) : e.detail })));
  }
  async function measured() {
    const stats = (await Promise.all(names.map((g) => live.ask<any>(g, "stats")))).filter(Boolean);
    const sum = (f: string) => stats.reduce((n, s) => n + s[f], 0), total = sum("calls"), narrowed = sum("narrowed");
    let box: number | null = null;
    for (const f of ["memory.current", "memory/memory.usage_in_bytes"]) {
      try { box ??= Math.round(Number(readFileSync(`/sys/fs/cgroup/${f}`, "utf8")) / 1048576); } catch { /* the other version of cgroups, or no container */ }
    }
    return {
      gateways: stats, perSecond: sum("perSecond"), calls: total, historyCalls,
      targets: [
        { name: `99 of 100 decisions under ${DECIDE_TARGET_MS} ms`, of: total, bad: sum("slow"), allowed: total * SLOW_TARGET },
        { name: "At most 1 of 1,000 calls of narrowed keys refused unexpectedly", of: narrowed, bad: sum("unexpected"), allowed: narrowed * REFUSAL_TARGET },
      ],
      memoryMb: { control: Math.round(process.memoryUsage.rss() / 1048576), callers: live.callersMemoryMb, ...Object.fromEntries(stats.map((s) => [`gateway ${s.gateway}`, s.memoryMb])), "whole container": box },
    };
  }

  app.get("/api/state", async (req, reply) => {
    const org = await orgOf(req, reply, true);
    live.seen(org);
    const [k, rows, counts, ev, m, job] = await Promise.all([knowledge(org), keyRows(pool, org), live.counts(org), events(org), measured(), pool.query("select job_changed from org where id = $1", [org])]);
    const by = new Map(rows.map((r) => [r.name, r]));
    const keys = KEYS.map((n) => list(by.get(n)!, k.analyses.get(n)!)), first = k.analyses.get(KEYS[0]!)!;
    return {
      headline: { keys: keys.length, couldDo: first.couldDo, busiest: Math.max(...keys.map((x) => x.didToday)), broken: k.stops.map((s) => s.key) },
      stops: k.stops, keys, seats: live.about(org), counts, events: ev, measured: m, jobChanged: job.rows[0].job_changed, callers: live.callers.get(org) ?? {}, now: Date.now(),
    };
  });

  app.get<{ Params: { key: string } }>("/api/keys/:key", async (req, reply) => {
    const org = await orgOf(req, reply), { row, analysis } = await keyOf(org, req.params.key), { universe } = await knowledge(org), counts = await live.counts(org);
    const grants = row.state === "everything" ? decided(analysis, row.answers) : row.grants;
    const keeps = Object.entries(universe).flatMap(([a, rs]) => rs.filter((r) => allowed(grants, a, r)).map((r) => `${a} ${r}`));
    const { rows: would } = await pool.query(`select c.at, c.would_refuse, s.operation, s.document from live_call c join call_shape s on s.org = c.org and s.id = c.shape
      where c.org = $1 and c.key = $2 and c.epoch = $3 and c.would_refuse <> '[]' order by c.at desc limit 3`, [org, row.name, row.epoch]);
    return {
      ...list(row, analysis), analysis, answers: row.answers, open: openQuestions(analysis, row.answers).map((q) => q.id), grants, goesAway: analysis.couldDo - keeps.length,
      could: universe, keeps,
      watching: { ms: row.watchedMs, needMs: MIN_WATCH_MS, calls: row.callsWatched, needCalls: MIN_CALLS, wouldRefuse: row.wouldRefuse, examples: would.map((w) => ({ at: w.at.getTime(), operation: w.operation, document: w.document, pairs: w.would_refuse })) },
      whyNot: whyNot({ analysis, row, counts }), runsLive: programs.some((p) => p.key === row.name && p.live !== null),
    };
  });

  const needSeat = (org: string) => {
    if (live.take(org)) return;
    const a = live.about(org);
    throw new Conflict([`All ${a.of} places for watching live are taken. One is free in ${Math.ceil(a.freeInSeconds / 60)} minutes at the latest. Everything else works.`]);
  };
  app.post<{ Params: { key: string } }>("/api/keys/:key/watch", async (req, reply) => {
    const org = await orgOf(req, reply), { row, analysis } = await keyOf(org, req.params.key);
    needSeat(org);
    await watch(pool, org, row, analysis);
    return { ok: true };
  });
  app.post("/api/watch-ready", async (req, reply) => {
    const org = await orgOf(req, reply), { analyses } = await knowledge(org);
    needSeat(org);
    const started: string[] = [];
    for (const row of await keyRows(pool, org)) {
      const a = analyses.get(row.name)!;
      if (row.state === "everything" && !row.revokedAt && a.advice === "narrow") { await watch(pool, org, row, a); started.push(row.name); }
    }
    return { started };
  });
  app.post("/api/live", async (req, reply) => { const org = await orgOf(req, reply); needSeat(org); return live.about(org); });
  app.delete("/api/live", async (req, reply) => { const org = await orgOf(req, reply); live.leave(org); return live.about(org); });

  app.post<{ Params: { key: string }; Body: { keep?: string; leave?: string; prefix?: string; addRefused?: boolean } }>("/api/keys/:key/answer", async (req, reply) => {
    const org = await orgOf(req, reply), { row, analysis } = await keyOf(org, req.params.key), b = req.body ?? {};
    let given: Answer;
    if (typeof b.keep === "string") given = { keep: b.keep };
    else if (typeof b.leave === "string") given = { leave: b.leave };
    else if (typeof b.prefix === "string") given = { prefix: b.prefix };
    else if (b.addRefused) {
      const { rows: [e] } = await pool.query("select detail from event where org = $1 and key = $2 and kind = 'went back' order by id desc limit 1", [org, row.name]);
      if (!e || row.state !== "went back") throw new Conflict(["Nothing was refused that could be added."]);
      given = { add: e.detail.refusals.map((r: { pair: Pair }) => r.pair) };
    } else return reply.code(422).send({ error: "Say keep, leave, prefix or addRefused." });
    if (row.state !== "everything") needSeat(org);
    await answer(pool, org, row, analysis, given);
    return { ok: true };
  });
  app.post<{ Params: { key: string } }>("/api/keys/:key/narrow", async (req, reply) => {
    const org = await orgOf(req, reply), before = await keyOf(org, req.params.key);
    if (!live.has(org) && before.row.state !== "everything" && before.row.state !== "narrowed") throw new Conflict(["Nobody is watching live now. Press Watch live calls."]);
    const counts = await live.exactCounts(org), { row, analysis } = await keyOf(org, req.params.key);
    await narrow(pool, org, { analysis, row, counts });
    return { ok: true };
  });

  app.post("/api/job", async (req, reply) => {
    const org = await orgOf(req, reply);
    await pool.query("update org set job_changed = true where id = $1", [org]);
    return { before: SYNC_JOB, after: SYNC_JOB_CHANGED };
  });
  app.post<{ Params: { gateway: string }; Body: { paused: boolean } }>("/api/gateways/:gateway/reports", async (req, reply) => {
    const org = await orgOf(req, reply);
    if (!names.includes(req.params.gateway)) return reply.code(404).send({ error: "There is no such gateway." });
    const paused = req.body?.paused === true, r = await live.ask<{ waiting: number }>(req.params.gateway, "pause", { org, paused });
    if (r) live.paused(org, req.params.gateway, paused);
    return r ?? reply.code(424).send({ error: "The gateway did not answer." });
  });

  const busyAttacks = new Set<string>();
  app.post<{ Params: { key: string } }>("/api/keys/:key/attacks", async (req, reply) => {
    const org = await orgOf(req, reply), { row, analysis } = await keyOf(org, req.params.key);
    if (busyAttacks.has(org) || busyAttacks.size >= 3) throw new Conflict(["The attacks are running already. Wait a moment."]);
    busyAttacks.add(org);
    try {
      const grants = row.state === "everything" ? decided(analysis, row.answers) : row.grants;
      return { key: row.name, results: await runAttacks({ pool, demoSecret: o.demoSecret, org, key: row.name, grants, gateways: urls, tokenUrl }) };
    } catch (e) {
      if (e instanceof TypeError || (e as Error).name === "TimeoutError") return reply.code(424).send({ error: "A gateway does not answer. Try again in a moment." });
      throw e;
    } finally { busyAttacks.delete(org); }
  });

  app.post<{ Params: { key: string } }>("/api/keys/:key/revoke", async (req, reply) => {
    const org = await orgOf(req, reply), { row } = await keyOf(org, req.params.key);
    if (row.revokedAt) throw new Conflict(["This key is already revoked."]);
    const headers = { "content-type": "application/json", "user-agent": "revoke-check", "x-api-key": `${row.id}.${secretFor(o.demoSecret, row.id)}` };
    const body = JSON.stringify({ query: `query StillWorks { graph(id: "shop") { id } }` });
    // The key is used at both gateways the whole time, so the first refusal is a real one.
    let revokedAt = 0;
    const probes = names.map(async (g) => {
      const until = Date.now() + 10_000;
      for (let worked = 0; Date.now() < until; await new Promise((r) => setTimeout(r, 2))) {
        const r = await fetch(`${o.gateways[g]}/graphql`, { method: "POST", headers, body, signal: AbortSignal.timeout(3000) }).catch(() => null);
        await r?.arrayBuffer();
        if (r?.status === 401) return { gateway: g, ms: Math.max(0, Date.now() - revokedAt), workedBefore: worked };
        if (r?.ok) worked++;
      }
      return { gateway: g, ms: null, workedBefore: 0 };
    });
    await new Promise((r) => setTimeout(r, 60));
    await revoke(pool, org, row);
    revokedAt = Date.now();
    const result = await Promise.all(probes);
    await pool.query("insert into event (org, key, kind, detail) values ($1,$2,'revoked',$3)", [org, row.name, { gateways: result }]);
    return { gateways: result };
  });

  app.post("/api/reset", async (req, reply) => {
    const old = cookieOf(req);
    if (old) live.leave(old);
    await fresh(req, reply);
    return { ok: true };
  });

  app.get("/api/traces", async (req, reply) => {
    const org = await orgOf(req, reply);
    return (await Promise.all(names.map((g) => live.ask<{ at: number }[]>(g, `traces?org=${org}`)))).flatMap((t) => t ?? []).sort((a, b) => b.at - a.at).slice(0, 12);
  });

  // --- an audit export: read in memory, answered, forgotten -------------------------------------
  app.post<{ Body: { csv?: string; mapping?: Mapping; keys?: string } }>("/api/export", { bodyLimit: MAX_BYTES * 2 }, async (req, reply) => {
    const { csv, mapping, keys } = req.body ?? {};
    if (typeof csv !== "string" || !csv.trim()) return reply.code(422).send({ error: "Paste a CSV file first." });
    if (Buffer.byteLength(csv) > MAX_BYTES) return reply.code(413).send({ error: "The file is larger than 5 MB." });
    try { return analyseExport(csv, mapping && typeof mapping === "object" ? mapping : {}, typeof keys === "string" ? keys.split(/[\s,;]+/) : []); } catch (e) {
      if (e instanceof CsvError) return reply.code(422).send({ error: e.message });
      throw e;
    }
  });
  app.get("/api/sample-export.csv", async (req, reply) => {
    const org = await orgOf(req, reply);
    const { rows } = await pool.query("select at, action, resource_type, resource_id, actor_type, key_id, graph_id from audit where org = $1 order by id", [org]);
    const q = (s: string) => (/[",\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s);
    return reply.type("text/csv").header("content-disposition", "attachment; filename=audit.csv").send(
      ["time,action,resource type,resource id,actor type,key id,graph id", ...rows.map((r) => [r.at.toISOString(), r.action, r.resource_type, r.resource_id, r.actor_type, r.key_id.replace(`${org}.`, ""), r.graph_id].map(q).join(","))].join("\n"));
  });

  // --- the token service -----------------------------------------------------------------------
  const callback = oauth.callback();
  app.register(async (inner) => {
    inner.removeAllContentTypeParsers();
    inner.addContentTypeParser("*", (_req, _payload, done) => done(null));
    inner.all("/*", (req, reply) => {
      reply.hijack();
      req.raw.url = req.raw.url!.replace(/^\/oauth/, "");
      callback(req.raw, reply.raw);
    });
  }, { prefix: "/oauth" });

  // --- for the gateways and the callers only ------------------------------------------------------
  app.register(async (inner) => {
    inner.addHook("onRequest", async (req, reply) => { if (req.headers["x-internal"] !== o.internalToken) return reply.code(404).send({ error: "not found" }); });
    inner.post<{ Body: Report }>("/reports", { bodyLimit: 4 * 1024 * 1024 }, async (req, reply) => {
      if (!(await pool.query("select 1 from org where id = $1", [req.body.org])).rowCount) return reply.code(410).send({ error: "gone" });
      try { return await collect(pool, req.body); } catch (e) {
        if ((e as { code?: string }).code === "23503") return reply.code(410).send({ error: "gone" });
        throw e;
      }
    });
    inner.post<{ Body: { memoryMb: number; orgs: Record<string, Record<string, CallerState>> } }>("/callers", async (req) => {
      live.callersMemoryMb = req.body.memoryMb; live.callersSeen = Date.now();
      for (const [org, s] of Object.entries(req.body.orgs)) if (live.has(org)) live.callers.set(org, s);
      const orgs = live.orgs;
      const { rows } = await pool.query("select id, job_changed from org where id = any($1)", [orgs]);
      return { orgs: rows.map((r) => ({ org: r.id, jobChanged: r.job_changed })) };
    });
  }, { prefix: "/internal" });

  const registry = new Registry();
  new Gauge({ name: "narrow_process_memory_bytes", help: "Resident memory", labelNames: ["process"], registers: [registry], collect() { this.set({ process: "control" }, process.memoryUsage.rss()); } });
  new Gauge({ name: "narrow_live_visitors", help: "Visitors who watch live now", registers: [registry], collect() { this.set(live.orgs.length); } });
  app.get("/metrics", async (_req, reply) => {
    const parts = await Promise.all([registry.getMetricsAsJSON(), ...names.map((g) => live.ask<any>(g, "metrics.json"))]);
    return reply.type("text/plain; version=0.0.4").send(await AggregatorRegistry.aggregate(parts.filter(Boolean) as any).metrics());
  });

  const web = o.webDir && existsSync(o.webDir) ? o.webDir : null;
  app.get("/narrow.mjs", async (_req, reply) => {
    try { return reply.type("text/javascript").header("content-disposition", "attachment; filename=narrow.mjs").send(await readFile(join(web ?? "dist/web", "..", "narrow.js"))); } catch { return reply.code(404).send({ error: "The tool is not built." }); }
  });

  // --- the page -----------------------------------------------------------------------------------
  const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml" };
  app.get("/*", async (req, reply) => {
    if (!web) return reply.code(404).send({ error: "The page is not built." });
    const path = normalize(new URL(req.url, "http://x").pathname), file = path === "/" ? "/index.html" : path;
    if (file.includes("..") || !TYPES[extname(file)]) return reply.code(404).send({ error: "not found" });
    try {
      const data = await readFile(join(web, file));
      return reply.type(TYPES[extname(file)]!).header("cache-control", file.startsWith("/assets/") ? "public, max-age=31536000, immutable" : "no-cache").send(data);
    } catch { return reply.code(404).send({ error: "not found" }); }
  });

  const sweep = setInterval(() => removeOld(pool).catch((e) => console.error(`clean up: ${e.message}`)), 60_000);
  return { app, pool, live, async stop() { clearInterval(sweep); live.stop(); await app.close(); await pool.end(); } };
}
