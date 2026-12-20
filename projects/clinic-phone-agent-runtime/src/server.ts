import { createServer } from "node:http";
import type { IncomingMessage, ServerResponse } from "node:http";
import { readFileSync } from "node:fs";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { WebSocketServer } from "ws";
import type { WebSocket } from "ws";
import { handleTwilio, runLoad, simulateTwilio } from "./api.ts";
import { runGraphql, PRESETS } from "./graphql.ts";
import { CLINIC } from "./pms.ts";
import { redact } from "./redact.ts";
import type { Flavor, Mode } from "./pms.ts";
import { admission, Busy, closeSession, openSession, runTurn } from "./runtime.ts";
import type { Session } from "./runtime.ts";
import { TOOL_NAMES } from "./tools.ts";
import { allWorlds, getWorld, resetWorld } from "./world.ts";
import type { Channel, World } from "./world.ts";
import { sleep } from "./util.ts";

const PUBLIC = join(fileURLToPath(new URL(".", import.meta.url)), "..", "public");
const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml" };
const files = new Map<string, Buffer>();
function asset(name: string): Buffer | undefined {
  if (!files.has(name) || process.env.DEV_RELOAD) {
    try {
      files.set(name, readFileSync(join(PUBLIC, name)));
    } catch {
      return undefined;
    }
  }
  return files.get(name);
}

const SID = /^[a-z0-9-]{8,48}$/;
const hits = new Map<string, { n: number; t: number }>();

function limited(ip: string): boolean {
  const now = Date.now();
  const h = hits.get(ip);
  if (!h || now - h.t > 60000) {
    hits.set(ip, { n: 1, t: now });
    if (hits.size > 5000) hits.clear();
    return false;
  }
  return ++h.n > 240;
}

function send(res: ServerResponse, status: number, body: string | Buffer, type = "application/json", headers: Record<string, string> = {}): void {
  res.writeHead(status, { "content-type": type, "cache-control": "no-store", "x-content-type-options": "nosniff", ...headers });
  res.end(body);
}

function json(res: ServerResponse, status: number, v: unknown): void {
  send(res, status, JSON.stringify(v));
}

async function readBody(req: IncomingMessage): Promise<string> {
  let n = 0;
  const chunks: Buffer[] = [];
  for await (const c of req) {
    n += (c as Buffer).length;
    if (n > 65536) throw new Error("body too large");
    chunks.push(c as Buffer);
  }
  return Buffer.concat(chunks).toString("utf8");
}

function worldFor(sid: string | null | undefined): World | null {
  return sid && SID.test(sid) ? getWorld(sid) : null;
}

function snapshot(w: World) {
  const p = w.pms;
  const verify = w.audit.verify();
  return {
    clinic: CLINIC,
    pms: { mode: p.mode, flavor: p.flavor, calls: p.calls, lastWire: p.lastWire ?? null },
    breaker: { state: w.breaker.state, fails: w.breaker.fails, trips: w.breaker.trips },
    outbox: w.outbox,
    sms: w.sms.slice(-12).reverse(),
    tasks: w.tasks.slice(-6).reverse(),
    audit: { count: w.audit.entries.length, verify, tail: w.audit.entries.slice(-14).reverse() },
    admission: { ...admission },
    openSlots: w.store.slots.filter((s) => !s.taken).length,
    appointments: w.store.appts.filter((a) => a.status === "booked").length,
    calls: w.calls.length,
    tools: TOOL_NAMES,
  };
}

function hostOf(req: IncomingMessage): { host: string; proto: string } {
  const host = String(req.headers["x-forwarded-host"] ?? req.headers.host ?? "demo");
  const proto = String(req.headers["x-forwarded-proto"] ?? "https").split(",")[0];
  return { host, proto };
}

async function route(req: IncomingMessage, res: ServerResponse): Promise<void> {
  const url = new URL(req.url ?? "/", "http://x");
  const path = url.pathname;
  const ip = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "").split(",")[0].trim();
  if (path === "/health") return json(res, 200, { ok: true, worlds: allWorlds().length, liveCalls: admission.live });
  if (req.method === "GET") {
    const name = path === "/" ? "index.html" : path.slice(1);
    if (/^[\w.-]+$/.test(name)) {
      const a = asset(name);
      if (a) return send(res, 200, a, TYPES[extname(name)] ?? "application/octet-stream");
    }
    if (path === "/api/state") {
      const w = worldFor(url.searchParams.get("sid"));
      return w ? json(res, 200, snapshot(w)) : json(res, 400, { error: "bad sid" });
    }
    if (path === "/api/graphql-presets") return json(res, 200, PRESETS);
    return json(res, 404, { error: "not found" });
  }
  if (req.method !== "POST") return json(res, 405, { error: "method not allowed" });
  if (limited(ip)) return json(res, 429, { error: "slow down: 240 requests a minute per address" });

  const raw = await readBody(req);
  if (path.startsWith("/twilio/")) {
    const w = worldFor(url.searchParams.get("w"));
    if (!w) return json(res, 400, { error: "add ?w=<world id> to the webhook URL" });
    const { host, proto } = hostOf(req);
    const out = await handleTwilio(w, { path, publicUrl: `${proto}://${host}${path}${url.search}`, headers: req.headers as Record<string, string>, body: raw });
    return send(res, out.status, out.body, out.type, out.headers);
  }
  let body: any = {};
  try {
    body = raw ? JSON.parse(raw) : {};
  } catch {
    return json(res, 400, { error: "invalid JSON" });
  }
  const w = worldFor(body.sid ?? url.searchParams.get("sid"));
  if (path === "/api/load") {
    const r = await runLoad({ calls: Number(body.calls) || 200, limit: Number(body.limit) || 32, spreadMs: Number(body.spreadMs) || 1500 });
    return "busy" in r ? json(res, 429, { error: "a load run is already in progress; try again in a few seconds" }) : json(res, 200, r);
  }
  if (!w) return json(res, 400, { error: "bad sid" });
  switch (path) {
    case "/api/reset": {
      for (const s of [...w.sessions.values()]) closeSession(s);
      resetWorld(w.id);
      return json(res, 200, { ok: true });
    }
    case "/api/pms/mode": {
      if (!["ok", "slow", "down"].includes(body.mode)) return json(res, 400, { error: "mode must be ok, slow or down" });
      w.pms.mode = body.mode as Mode;
      w.audit.append("operator", "pms.mode", "-", [], body.mode);
      return json(res, 200, snapshot(w));
    }
    case "/api/pms/flavor": {
      if (!["rest", "legacy"].includes(body.flavor)) return json(res, 400, { error: "flavor must be rest or legacy" });
      w.pms.flavor = body.flavor as Flavor;
      return json(res, 200, snapshot(w));
    }
    case "/api/pms/take-slot": {
      const s = w.sessions.get(String(body.sessionId));
      const target = s?.offered[0] ?? w.store.slots.find((x) => !x.taken && !x.day.startsWith("Mon 11"));
      if (!target) return json(res, 409, { error: "no open slot to take" });
      const t = w.store.slots.find((x) => x.id === target.id)!;
      t.taken = true;
      w.audit.append("front-desk", "slot.taken.manually", "-", [], t.id);
      return json(res, 200, { taken: `${t.day} at ${t.time} with ${t.vet}`, state: snapshot(w) });
    }
    case "/api/outbox/drain": {
      if (body.closeBreaker) w.breaker.reset();
      const r = await w.drainOutbox();
      return json(res, 200, { drain: r, state: snapshot(w) });
    }
    case "/api/audit/tamper": {
      const seq = Number(body.seq) || Math.max(1, w.audit.entries.length - 3);
      const e = w.audit.tamper(seq);
      return e ? json(res, 200, { tampered: seq, state: snapshot(w) }) : json(res, 404, { error: "no such entry" });
    }
    case "/api/twilio/simulate": {
      const { host, proto } = hostOf(req);
      if (!["sms", "tampered", "replay", "voice-start"].includes(body.kind)) return json(res, 400, { error: "bad kind" });
      const out = await simulateTwilio(w, host, proto, body.kind, String(body.body ?? "Hi, can I book Biscuit for shots?").slice(0, 300), String(body.from ?? "+14155550142"));
      return json(res, 200, { sim: out, state: snapshot(w) });
    }
    case "/api/redact":
      return json(res, 200, redact(String(body.text ?? "").slice(0, 500)));
    case "/api/graphql":
      return json(res, 200, await runGraphql(w, String(body.query ?? ""), body.variables));
    case "/api/session": {
      try {
        const o = await openSession(w, { channel: (body.channel === "sms" ? "sms" : "voice") as Channel, from: String(body.from ?? "+14155550142") });
        return json(res, 200, { sessionId: o.session.id, greeting: o.greeting, tools: o.tools });
      } catch (e) {
        if (e instanceof Busy) return json(res, 503, { error: "all lines busy" });
        throw e;
      }
    }
    case "/api/turn": {
      const s = w.sessions.get(String(body.sessionId));
      if (!s) return json(res, 404, { error: "no such live session" });
      return json(res, 200, await runTurn(s, String(body.text ?? "").slice(0, 500)));
    }
  }
  return json(res, 404, { error: "not found" });
}

const server = createServer((req, res) => {
  route(req, res).catch((e) => {
    console.error(e);
    if (!res.headersSent) json(res, 500, { error: "internal error" });
  });
});

interface Conn { fast?: boolean; ws: WebSocket; world: World; session?: Session; barge?: { spoken: number; total: number; ms: number }; speaking?: { abort: AbortController; spoken: number; total: number; done: Promise<void> }; chain: Promise<void> }

const wss = new WebSocketServer({ noServer: true, maxPayload: 8192 });
server.on("upgrade", (req, socket, head) => {
  const u = new URL(req.url ?? "/", "http://x");
  const w = u.pathname === "/ws" ? worldFor(u.searchParams.get("sid")) : null;
  if (!w) return socket.destroy();
  wss.handleUpgrade(req, socket, head, (ws) => attach(ws, w));
});

function attach(ws: WebSocket, world: World): void {
  const c: Conn = { ws, world, chain: Promise.resolve() };
  const out = (m: unknown) => ws.readyState === ws.OPEN && ws.send(JSON.stringify(m));
  ws.on("message", (data) => {
    let m: any;
    try {
      m = JSON.parse(String(data));
    } catch {
      return;
    }
    if ((m.type === "barge_in" || m.type === "turn") && c.speaking) {
      c.barge = { spoken: c.speaking.spoken, total: c.speaking.total, ms: 0 };
      c.speaking.abort.abort();
      if (m.type === "barge_in") return;
    }
    c.chain = c.chain.then(() => handle(c, m, out)).catch((e) => {
      console.error(e);
      out({ type: "error", message: "internal error" });
    });
  });
  ws.on("close", () => {
    c.speaking?.abort.abort();
    if (c.session) closeSession(c.session);
  });
}

async function speak(c: Conn, out: (m: unknown) => void, text: string): Promise<{ spoken: string; truncated: boolean; cancelMs: number }> {
  const words = text.split(/\s+/);
  const abort = new AbortController();
  let spoken = 0;
  const sp = { abort, spoken: 0, total: words.length, done: Promise.resolve() };
  c.speaking = sp;
  let cancelAt = 0;
  abort.signal.addEventListener("abort", () => { cancelAt = performance.now(); }, { once: true });
  for (let i = 0; i < words.length; i += 2) {
    if (abort.signal.aborted) break;
    out({ type: "say", text: words.slice(i, i + 2).join(" "), i: Math.min(words.length, i + 2), n: words.length });
    spoken = Math.min(words.length, i + 2);
    sp.spoken = spoken;
    await sleep(c.fast ? 25 : Number(process.env.SPEECH_CHUNK_MS ?? 150), abort.signal);
  }
  c.speaking = undefined;
  const cancelMs = cancelAt ? performance.now() - cancelAt : 0;
  if (c.barge) c.barge.ms = cancelMs;
  return { spoken: words.slice(0, spoken).join(" "), truncated: spoken < words.length, cancelMs };
}

async function handle(c: Conn, m: any, out: (m: unknown) => void): Promise<void> {
  if (m.type === "start") {
    if (c.session) closeSession(c.session);
    c.fast = !!m.fast;
    c.world = getWorld(c.world.id);
    try {
      const o = await openSession(c.world, { channel: m.channel === "sms" ? "sms" : "voice", from: String(m.from ?? "+14155550142") });
      c.session = o.session;
      out({ type: "started", sessionId: o.session.id, channel: o.session.channel, callId: o.session.callId, tools: o.tools, state: (await import("./runtime.ts")).stateView(o.session) });
      out({ type: "agent", text: o.greeting });
      if (o.session.channel === "voice") {
        const r = await speak(c, out, o.greeting);
        out({ type: "spoke", ...r });
      }
    } catch (e) {
      if (e instanceof Busy) out({ type: "busy", message: "All lines are busy. The runtime refuses new calls above its limit instead of degrading the ones in progress." });
      else throw e;
    }
    return;
  }
  const s = c.session;
  if (m.type === "end") {
    if (s) closeSession(s);
    c.session = undefined;
    out({ type: "ended" });
    return;
  }
  if (m.type !== "turn" || !s || s.ended) {
    out({ type: "error", message: "no live call: press Start call first" });
    return;
  }
  const text = String(m.text ?? "").slice(0, 500).trim();
  if (!text) return;
  let barged: string | undefined;
  if (c.barge) {
    barged = `caller spoke after ${c.barge.spoken} of ${c.barge.total} words; synthesizer cancelled in ${c.barge.ms.toFixed(1)} ms`;
    out({ type: "barge", detail: barged, spoken: c.barge.spoken, total: c.barge.total });
    c.barge = undefined;
  }
  out({ type: "caller", text });
  const r = await runTurn(s, text, { bargedIn: barged });
  out({ type: "result", result: r });
  out({ type: "agent", text: r.reply, agent: r.agent });
  if (s.channel === "voice") {
    const sp = await speak(c, out, r.reply);
    if (sp.truncated) {
      const last = [...s.history].reverse().find((h) => h.who === "agent");
      if (last) {
        last.spoken = sp.spoken;
        last.truncated = true;
      }
    }
    out({ type: "spoke", ...sp });
  }
  if (r.ended) {
    c.session = undefined;
    out({ type: "ended" });
  }
}

setInterval(() => {
  for (const w of allWorlds()) {
    if (w.pendingOutbox()) w.drainOutbox().catch(() => undefined);
    for (const s of [...w.sessions.values()]) if (Date.now() - w.used > 10 * 60000) closeSession(s);
  }
}, 2000).unref();

const port = Number(process.env.PORT ?? 8080);
server.listen(port, "0.0.0.0", () => console.log(`clinic-phone-agent-runtime listening on ${port}`));
