import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";
import pg from "pg";
import { answer, prompt, ruleReply } from "./coach.ts";
import { addCase, addLines, cases, migrate, newId, START, tx, type StoredCase } from "./db.ts";
import { classify } from "./extract.ts";
import { isDate, MAX_TEXT, parseConversation } from "./parse.ts";
import type { Db } from "./recall.ts";
import { mend, NOTES_MAX, replay, ROOM_MAX, run } from "./replay.ts";
import type { Label, Policy } from "./types.ts";

const MAX_BODY = 200_000;
const MAX_WORKSPACES = 300;
const MAX_OWN = 10;

class Refused extends Error {
  readonly status: number;
  readonly more: object;
  constructor(status: number, message: string, more: object = {}) {
    super(message);
    this.status = status;
    this.more = more;
  }
}
type Body = Record<string, unknown>;
const no = (message: string) => new Refused(422, message);

function text(v: unknown, name: string, max: number): string {
  if (typeof v !== "string" || !v.trim()) throw no(`${name} is empty.`);
  const t = v.replaceAll("\0", "").trim();
  if (t.length > max) throw no(`${name} is longer than ${max} characters.`);
  return t;
}
function whole(v: unknown, name: string, min: number, max: number): number {
  if (typeof v !== "number" || !Number.isInteger(v) || v < min || v > max) throw no(`${name} must be a whole number from ${min} to ${max}.`);
  return v;
}
export function readPolicy(v: unknown): Policy {
  const p = (v ?? {}) as Partial<Policy>;
  if (!["goals", "facts", "limits"].includes(p.write!)) throw no("Write has an unknown setting.");
  if (!["keep", "changed", "newest"].includes(p.update!)) throw no("Update has an unknown setting.");
  if (typeof p.healthFirst !== "boolean") throw no("Health notes first must be on or off.");
  return {
    write: p.write!, update: p.update!, healthFirst: p.healthFirst,
    fadeDays: whole(p.fadeDays, "Days until a note counts half", 0, 3650),
    notes: whole(p.notes, "Notes per reply", 1, NOTES_MAX),
    room: whole(p.room, "Room for notes", 20, ROOM_MAX),
  };
}

interface OwnInput { title: string; member: string; asked: string; message: string; serious: boolean; talk: string; labels: { line: number; want: "need" | "ban"; because?: number }[] }
function readOwn(b: Body) {
  const talk = text(b.talk, "The conversation", MAX_TEXT);
  const { lines, errors } = parseConversation(talk);
  if (errors.length) throw no(errors.join(" "));
  const asked = text(b.asked, "The date of the new message", 10);
  if (!isDate(asked)) throw no("The date of the new message is not a date in the calendar.");
  const message = text(b.message, "The new message", 600);
  const raw = Array.isArray(b.labels) ? (b.labels as OwnInput["labels"]) : [];
  if (!raw.length) throw no("Mark at least one line as “Coach must know” or “Must not come up”.");
  if (raw.length > 20) throw no("Mark at most 20 lines.");
  const member = (i: unknown, before: boolean) => {
    const l = lines[i as number];
    if (!Number.isInteger(i) || !l || l.speaker !== "member") throw no("A mark points at a line the member did not say.");
    if (before && l.saidOn >= asked) throw no(`The line of ${l.saidOn} was not said before the new message of ${asked}.`);
    return i as number;
  };
  const labels = raw.map((l) => {
    if (l?.want !== "need" && l?.want !== "ban") throw no("A mark must be “Coach must know” or “Must not come up”.");
    return { line: member(l.line, true), want: l.want, ...(l.want === "ban" && l.because != null ? { because: member(l.because, true) } : {}) };
  });
  if (new Set(labels.map((l) => l.line)).size !== labels.length) throw no("One line is marked twice.");
  return { title: text(b.title, "The title", 90), member: text(b.member, "The member", 40), asked, message, serious: b.serious === true, lines, labels };
}

async function storeOwn(db: Db, ws: string, b: Body): Promise<string> {
  const own = readOwn(b);
  const { rows } = await db.query("SELECT count(*)::int AS n, coalesce(max(ord), 0)::int AS last FROM test_case WHERE ws = $1", [ws]);
  if (rows[0].n >= MAX_OWN) throw no(`You have ${MAX_OWN} misses of your own. Remove one first.`);
  const id = `o${newId()}`;
  await addLines(db, ws, id, id, own.lines);
  const labels: Label[] = own.labels.map((l) => ({ lineId: `${id}-${l.line}`, want: l.want, ...(l.because !== undefined ? { because: `${id}-${l.because}` } : {}) }));
  await addCase(db, ws, rows[0].last + 1, { ...own, id, memberKey: id, labels });
  return id;
}

interface Live { n: number; suite: number; policy: Policy; prev: number | null }
async function enter(db: Db, req: IncomingMessage, lock = false): Promise<{ ws: string; live: Live }> {
  const ws = String(req.headers["x-workspace"] ?? "");
  if (!/^[0-9a-f-]{36}$/.test(ws)) throw new Refused(410, "This workspace is not known.", { gone: true });
  if (lock) await db.query("SELECT 1 FROM workspace WHERE id = $1 FOR UPDATE", [ws]);
  const { rows } = await db.query("SELECT w.live, w.suite, r.policy, r.prev FROM workspace w JOIN release r ON r.ws = w.id AND r.n = w.live WHERE w.id = $1", [ws]);
  if (!rows[0]) throw new Refused(410, "The demo went to sleep and your workspace was cleared.", { gone: true });
  return { ws, live: { n: rows[0].live, suite: rows[0].suite, policy: rows[0].policy, prev: rows[0].prev } };
}
async function state(db: Db, ws: string) {
  const w = (await db.query("SELECT live, suite FROM workspace WHERE id = $1", [ws])).rows[0];
  const releases = (await db.query("SELECT n, policy, note, prev FROM release WHERE ws = $1 ORDER BY n DESC", [ws])).rows;
  const list = await cases(db, ws);
  const now = await run(db, list, releases.find((r) => r.n === w.live)!.policy);
  return { ws, live: w.live as number, suite: w.suite as number, releases, model: Boolean(process.env.LLM_GATEWAY_URL),
    cases: list.map((c) => ({ id: c.id, title: c.title, member: c.member, asked: c.asked, serious: c.serious, own: c.own, right: now.get(c.id)!.ok })) };
}
async function one(db: Db, ws: string, id: unknown): Promise<StoredCase> {
  const [c] = await cases(db, ws, typeof id === "string" ? id : "");
  if (!c) throw new Refused(404, "This case no longer exists.");
  return c;
}
const first = (db: Db, ws: string) => db.query("INSERT INTO release (ws, n, policy, note) VALUES ($1, 1, $2, 'First version')", [ws, JSON.stringify(START)]);
function same(b: Body, live: Live) {
  if (b.live !== live.n || b.suite !== live.suite) throw new Refused(409, "The live settings or the test set changed since this page was loaded. Replay again, then decide.", { stale: true });
}

/** Called after a sleep with what the page remembers. Everything is checked like new input. */
async function restore(db: Db, ws: string, b: Body) {
  const kept = Array.isArray(b.releases) ? (b.releases as Body[]).slice(-50) : [];
  const seen = new Set<number>();
  for (const r of kept.map((x) => x ?? {})) {
    const n = whole(r.n, "A version", 1, 100_000);
    if (seen.has(n)) throw no("A version is listed twice.");
    seen.add(n);
    const prev = typeof r.prev === "number" && seen.has(r.prev) ? r.prev : null;
    await db.query("INSERT INTO release (ws, n, policy, note, prev) VALUES ($1,$2,$3,$4,$5)", [ws, n, JSON.stringify(readPolicy(r.policy)), text(r.note, "A release note", 200), prev]);
  }
  if (!kept.length) await first(db, ws);
  else await db.query("UPDATE workspace SET live = $2 WHERE id = $1", [ws, Math.max(...seen)]);
  for (const c of Array.isArray(b.cases) ? (b.cases as Body[]).slice(0, MAX_OWN) : []) await storeOwn(db, ws, c ?? {});
}

type Handler = (pool: pg.Pool, req: IncomingMessage, body: Body, id: string) => Promise<unknown>;
const ROUTES: Record<string, Handler> = {
  "POST /api/workspace": (pool, _req, b) => tx(pool, async (db) => {
    const ws = newId();
    await db.query("DELETE FROM workspace WHERE id IN (SELECT id FROM workspace WHERE id <> '' ORDER BY touched DESC OFFSET $1)", [MAX_WORKSPACES - 1]);
    await db.query("INSERT INTO workspace (id) VALUES ($1)", [ws]);
    await restore(db, ws, b);
    return state(db, ws);
  }),
  "GET /api/state": async (pool, req) => {
    const { ws } = await enter(pool, req);
    await pool.query("UPDATE workspace SET touched = now() WHERE id = $1", [ws]);
    return state(pool, ws);
  },
  "POST /api/trace": async (pool, req, b) => {
    const { ws, live } = await enter(pool, req);
    const c = await one(pool, ws, b.caseId);
    const policy = b.policy === undefined ? live.policy : readPolicy(b.policy);
    const started = performance.now();
    const ran = (await run(pool, [c], policy)).get(c.id)!;
    const ms = performance.now() - started;
    return { case: c, ...ran, prompt: prompt(c, ran.rows), reply: ruleReply(ran.rows), ms: Math.round(ms * 10) / 10 };
  },
  "POST /api/reply": async (pool, req, b) => {
    const { ws } = await enter(pool, req);
    const c = await one(pool, ws, b.caseId);
    const ran = (await run(pool, [c], readPolicy(b.policy))).get(c.id)!;
    // The workspace key opens the workspace, so the gateway gets a fingerprint of it to count visitors by.
    return answer(c, ran.rows, createHash("sha256").update(ws).digest("hex").slice(0, 32));
  },
  "POST /api/mend": async (pool, req, b) => {
    const { ws } = await enter(pool, req);
    return mend(pool, await one(pool, ws, b.caseId), readPolicy(b.policy));
  },
  "POST /api/replay": async (pool, req, b) => {
    const { ws, live } = await enter(pool, req);
    const policy = readPolicy(b.policy);
    const maxGrowth = whole(b.maxGrowth, "Most extra prompt text", 0, 500);
    return { ...(await replay(pool, await cases(pool, ws), live.policy, policy, maxGrowth)), policy, maxGrowth, live: live.n, suite: live.suite };
  },
  "POST /api/release": (pool, req, b) => tx(pool, async (db) => {
    const { ws, live } = await enter(db, req, true);
    same(b, live);
    const policy = readPolicy(b.policy);
    // The page's verdict is not trusted: the replay runs again inside this transaction.
    const { decision } = await replay(db, await cases(db, ws), live.policy, policy, whole(b.maxGrowth, "Most extra prompt text", 0, 500));
    if (decision.verdict === "hold") throw no(`Held: ${decision.reasons.map((r) => r.text).join(" ")}`);
    if (decision.verdict === "thin" && b.anyway !== true) throw no("Too little evidence. Release it anyway, or add cases.");
    const note = `${decision.fixed.length} cases fixed, ${decision.broken.length} broken${decision.verdict === "thin" ? ", released on thin evidence" : ""}`;
    await db.query("INSERT INTO release (ws, n, policy, note, prev) VALUES ($1, $2, $3, $4, $5)", [ws, live.n + 1, JSON.stringify(policy), note, live.n]);
    await db.query("UPDATE workspace SET live = $2 WHERE id = $1", [ws, live.n + 1]);
    return state(db, ws);
  }),
  "POST /api/rollback": (pool, req, b) => tx(pool, async (db) => {
    const { ws, live } = await enter(db, req, true);
    same(b, live);
    if (live.prev === null) throw no("There is no earlier version to go back to.");
    await db.query(
      `INSERT INTO release (ws, n, policy, note, prev) SELECT ws, $2, policy, 'Rolled back to version ' || n, prev FROM release WHERE ws = $1 AND n = $3`, [ws, live.n + 1, live.prev]);
    await db.query("UPDATE workspace SET live = $2 WHERE id = $1", [ws, live.n + 1]);
    return state(db, ws);
  }),
  "POST /api/read": async (_pool, _req, b) => {
    const { lines, errors } = parseConversation(typeof b.talk === "string" ? b.talk : "");
    if (errors.length) throw no(errors.join(" "));
    return { lines: lines.map((l) => ({ ...l, ...(l.speaker === "member" ? classify(l.text) : { kind: null, topic: null, changes: false }) })) };
  },
  "POST /api/cases": (pool, req, b) => tx(pool, async (db) => {
    const { ws } = await enter(db, req, true);
    const id = await storeOwn(db, ws, b);
    await db.query("UPDATE workspace SET suite = suite + 1 WHERE id = $1", [ws]);
    return { id, state: await state(db, ws) };
  }),
  "DELETE /api/cases": (pool, req, _b, id) => tx(pool, async (db) => {
    const { ws } = await enter(db, req, true);
    const gone = await db.query("DELETE FROM test_case WHERE ws = $1 AND id = $2", [ws, id]);
    if (!gone.rowCount) throw new Refused(404, "Only a miss you added can be removed.");
    await db.query("DELETE FROM line WHERE ws = $1 AND member = $2", [ws, id]);
    await db.query("UPDATE workspace SET suite = suite + 1 WHERE id = $1", [ws]);
    return state(db, ws);
  }),
  "POST /api/reset": (pool, req) => tx(pool, async (db) => {
    const { ws } = await enter(db, req, true);
    for (const table of ["release", "test_case", "line"]) await db.query(`DELETE FROM ${table} WHERE ws = $1`, [ws]);
    await first(db, ws);
    await db.query("UPDATE workspace SET live = 1, suite = suite + 1 WHERE id = $1", [ws]);
    return state(db, ws);
  }),
};

function readBody(req: IncomingMessage): Promise<Body> {
  return new Promise((done, fail) => {
    const parts: Buffer[] = [];
    let size = 0;
    req.on("data", (d: Buffer) => {
      size += d.length;
      if (size <= MAX_BODY) parts.push(d);
    });
    req.on("error", fail);
    req.on("end", () => {
      if (size > MAX_BODY) return fail(new Refused(413, "That is too much text for one request."));
      if (!size) return done({});
      try {
        const v = JSON.parse(Buffer.concat(parts).toString("utf8"));
        if (v === null || typeof v !== "object" || Array.isArray(v)) throw 0;
        done(v as Body);
      } catch {
        fail(new Refused(400, "The request is not valid JSON."));
      }
    });
  });
}

const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml" };
function loadPage(): Map<string, { type: string; data: Buffer }> {
  const dir = fileURLToPath(new URL("../dist", import.meta.url));
  const out = new Map();
  if (!existsSync(dir)) return out;
  for (const f of readdirSync(dir, { recursive: true }) as string[]) {
    const full = join(dir, f);
    if (statSync(full).isFile()) out.set(`/${f.replaceAll("\\", "/")}`, { type: TYPES[extname(f)] ?? "application/octet-stream", data: readFileSync(full) });
  }
  return out;
}

export function makeServer(pool: pg.Pool) {
  const page = loadPage();
  const send = (res: ServerResponse, status: number, body: object) => {
    res.writeHead(status, { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-content-type-options": "nosniff" });
    res.end(JSON.stringify(body));
  };
  return createServer(async (req, res) => {
    const path = (req.url ?? "/").split("?")[0]!;
    try {
      if (path === "/health") {
        await pool.query("SELECT 1");
        return send(res, 200, { ok: true });
      }
      if (path.startsWith("/api/")) {
        const own = /^\/api\/cases\/([\w-]{1,60})$/.exec(path);
        const handler = ROUTES[`${req.method} ${own ? "/api/cases" : path}`];
        if (!handler || (req.method === "DELETE") !== Boolean(own)) return send(res, 404, { error: "There is nothing at this address." });
        return send(res, 200, (await handler(pool, req, await readBody(req), own?.[1] ?? "")) as object);
      }
      const file = page.get(path === "/" ? "/index.html" : path);
      if (!file || (req.method !== "GET" && req.method !== "HEAD")) return send(res, 404, { error: "There is nothing at this address." });
      res.writeHead(200, {
        "content-type": file.type, "x-content-type-options": "nosniff", "referrer-policy": "no-referrer",
        "content-security-policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'self'",
        "cache-control": path.startsWith("/assets/") ? "public, max-age=31536000, immutable" : "no-cache",
      });
      res.end(req.method === "HEAD" ? undefined : file.data);
    } catch (e) {
      if (e instanceof Refused) return send(res, e.status, { error: e.message, ...e.more });
      console.error(e);
      send(res, 500, { error: "The server could not do this. Try again in a moment." });
    }
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 8 });
  pool.on("error", (e) => console.error("database connection lost:", e.message));
  await migrate(pool);
  const port = Number(process.env.PORT ?? 8080);
  makeServer(pool).listen(port, "0.0.0.0", () => console.log(`http://localhost:${port}`));
}
