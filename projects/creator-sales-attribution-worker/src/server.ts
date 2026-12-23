import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import type { IncomingMessage, ServerResponse } from "node:http";
import { fileURLToPath } from "node:url";
import type pg from "pg";
import { MISSING, migrate, openPool, reset, tx } from "./db.ts";
import { ingest, replayDead } from "./queue.ts";
import { salesBatch } from "./sample.ts";

export const MAX_BATCHES = 8;
const MAX_EVENTS = 2000;

async function state(pool: pg.Pool) {
  const q = async (sql: string) => (await pool.query(sql)).rows;
  const [queue] = await q(`select
    count(*) filter (where state = 'ready')::int waiting,
    count(*) filter (where state = 'running')::int running,
    count(*) filter (where state = 'done')::int done,
    count(*) filter (where state = 'dead')::int dead from jobs`);
  const [control] = await q(`select batch, crash_next, killed_on, coalesce(clock_timestamp() - beat < interval '2 seconds', false) worker_up from control`);
  const [checks] = await q(`select
    (select count(*) from (select 1 from ledger where kind = 'credit' group by order_id having count(*) > 1) d)::int paid_twice,
    (select coalesce(sum(deliveries - 1), 0) from events)::int duplicates,
    (select coalesce(sum(cents), 0) from ledger)::int owed_cents`);
  const creators = await q(`select creator,
    count(*) filter (where kind = 'credit')::int orders,
    coalesce(sum(cents) filter (where kind = 'credit'), 0)::int earned_cents,
    coalesce(-sum(cents) filter (where kind = 'reverse'), 0)::int refunded_cents,
    sum(cents)::int owed_cents
    from ledger group by creator order by creator`);
  const orders = await q(`select e.order_id,
    max(e.payload->>'campaign') campaign,
    max(e.payload->>'amountCents') amount_cents,
    (select sum(cents)::int from ledger l where l.order_id = e.order_id) commission_cents,
    (select string_agg(distinct creator, ', ') from ledger l where l.order_id = e.order_id) creator,
    bool_or(j.state = 'dead') dead,
    bool_or(j.state in ('ready','running')) working,
    bool_or(e.payload->>'type' = 'refund') refunded,
    max(j.last_error) problem
    from events e join jobs j using (event_id) group by e.order_id
    order by bool_or(j.state = 'dead') desc, e.order_id desc limit 80`);
  return { queue, ...control, checks, creators, orders };
}

async function body(req: IncomingMessage): Promise<unknown> {
  let data = "";
  for await (const chunk of req) {
    data += chunk;
    if (data.length > 4096) throw new HttpError(413, "the request body is too large");
  }
  try {
    return JSON.parse(data || "null");
  } catch {
    throw new HttpError(400, "the body is not JSON");
  }
}

class HttpError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function route(pool: pg.Pool, req: IncomingMessage, path: string): Promise<[number, unknown]> {
  const method = req.method ?? "GET";
  if (method === "GET" && path === "/health") {
    await pool.query("select 1");
    return [200, { ok: true }];
  }
  if (method === "GET" && path === "/api/state") return [200, await state(pool)];
  if (method === "GET" && path.startsWith("/api/orders/")) {
    const id = decodeURIComponent(path.slice("/api/orders/".length));
    const trace = (await pool.query("select to_char(at at time zone 'utc', 'HH24:MI:SS') at, note from trace where order_id = $1 order by id limit 60", [id])).rows;
    if (!trace.length) throw new HttpError(404, "no such order");
    const ledger = (await pool.query("select kind, creator, cents from ledger where order_id = $1 order by id", [id])).rows;
    return [200, { orderId: id, trace, ledger }];
  }
  if (method !== "POST") throw new HttpError(404, "not found");
  if (path === "/api/events") {
    const count = (await pool.query("select count(*)::int n from events")).rows[0].n;
    if (count >= MAX_EVENTS) throw new HttpError(409, "the demo is full, press Reset");
    const result = await ingest(pool, await body(req));
    return [result.status === "rejected" ? 422 : 202, result];
  }
  if (path === "/api/sample") {
    const next = await pool.query("update control set batch = batch + 1 where batch < $1 returning batch", [MAX_BATCHES]);
    if (!next.rows[0]) throw new HttpError(409, `that is ${MAX_BATCHES} batches, press Reset`);
    const sent = { queued: 0, duplicate: 0, rejected: 0 };
    for (const event of salesBatch(next.rows[0].batch)) sent[(await ingest(pool, event)).status]++;
    return [202, sent];
  }
  if (path === "/api/crash") {
    await pool.query("update control set crash_next = true");
    return [200, { armed: true }];
  }
  if (path === "/api/rate") {
    const added = await tx(pool, async (c) =>
      c.query("insert into rates values ($1,$2,$3) on conflict do nothing", [MISSING.campaign, MISSING.creator, MISSING.rateBps]),
    );
    return [200, { added: added.rowCount }];
  }
  if (path === "/api/replay") return [200, { replayed: await replayDead(pool) }];
  if (path === "/api/reset") {
    await reset(pool);
    return [200, { reset: true }];
  }
  throw new HttpError(404, "not found");
}

export function makeServer(pool: pg.Pool) {
  const page = readFile(fileURLToPath(new URL("../public/index.html", import.meta.url)));
  return createServer(async (req: IncomingMessage, res: ServerResponse) => {
    const path = (req.url ?? "/").split("?")[0]!;
    try {
      if (req.method === "GET" && path === "/") {
        res.writeHead(200, { "content-type": "text/html; charset=utf-8" }).end(await page);
        return;
      }
      const [status, out] = await route(pool, req, path);
      res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify(out));
    } catch (e) {
      const status = e instanceof HttpError ? e.status : 500;
      if (status === 500) console.error(e);
      const error = e instanceof HttpError ? e.message : "something went wrong";
      res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify({ error }));
    }
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const pool = openPool();
  await migrate(pool);
  makeServer(pool).listen(Number(process.env.PORT ?? 8080));
}
