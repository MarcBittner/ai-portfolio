import type pg from "pg";
import { tx } from "./db.ts";
import { decide, parseEvent } from "./decide.ts";
import type { Decision, Facts, ShopEvent } from "./decide.ts";

export const MAX_ATTEMPTS = 4;
export type Timing = { leaseMs: number; backoffMs: number };
export const TIMING: Timing = { leaseMs: 4000, backoffMs: 1500 };

const note = (c: pg.Pool | pg.PoolClient, orderId: string, text: string) =>
  c.query("insert into trace (order_id, note) values ($1,$2)", [orderId, text]);

export type Accepted = "queued" | "duplicate" | "rejected";

// The event and its job are written together, so an accepted event always has work queued for it.
export async function ingest(pool: pg.Pool, input: unknown): Promise<{ status: Accepted; error?: string }> {
  const raw = (typeof input === "object" && input !== null ? input : {}) as Record<string, unknown>;
  const eventId = typeof raw.eventId === "string" ? raw.eventId.slice(0, 80) : "";
  const orderId = typeof raw.orderId === "string" ? raw.orderId.slice(0, 80) : "";
  if (!eventId || !orderId) return { status: "rejected", error: "eventId and orderId are required" };
  const parsed = parseEvent(input);
  return tx(pool, async (c) => {
    const fresh = await c.query(
      `insert into events (event_id, order_id, payload) values ($1,$2,$3)
       on conflict (event_id) do update set deliveries = events.deliveries + 1
       returning deliveries`,
      [eventId, orderId, JSON.stringify(input)],
    );
    if (fresh.rows[0].deliveries > 1) {
      await note(c, orderId, `event ${eventId} was delivered again and ignored`);
      return { status: "duplicate" as const };
    }
    if (!parsed.ok) {
      await c.query("insert into jobs (event_id, state, last_error) values ($1,'dead',$2)", [eventId, parsed.error]);
      await note(c, orderId, `event ${eventId} rejected: ${parsed.error}`);
      return { status: "rejected" as const, error: parsed.error };
    }
    await c.query("insert into jobs (event_id) values ($1)", [eventId]);
    await note(c, orderId, `${parsed.value.type} event ${eventId} received and queued`);
    return { status: "queued" as const };
  });
}

export type Job = { id: string; event_id: string; order_id: string; attempts: number; payload: unknown };

// The claim commits on its own: if the worker dies afterwards, the lease runs out and another pass takes the job.
export async function claim(pool: pg.Pool, worker: string, timing: Timing = TIMING): Promise<Job | null> {
  return tx(pool, async (c) => {
    const r = await c.query(
      `with next as (
         select id, state from jobs
         where (state = 'ready' and run_at <= clock_timestamp()) or (state = 'running' and lease_until < clock_timestamp())
         order by run_at, id for update skip locked limit 1
       )
       update jobs j set state = 'running', attempts = j.attempts + 1, lease_until = clock_timestamp() + ($1 || ' milliseconds')::interval
       from next, events e where j.id = next.id and e.event_id = j.event_id
       returning j.id, j.event_id, j.attempts, e.order_id, e.payload, next.state as was`,
      [timing.leaseMs],
    );
    const job = r.rows[0];
    if (!job) return null;
    const taken = job.was === "running" ? "the last worker never finished; taken over" : "claimed";
    const type = (job.payload as { type?: string }).type;
    await note(c, job.order_id, `${type} event ${taken} by ${worker}, attempt ${job.attempts}`);
    return job as Job;
  });
}

async function facts(c: pg.PoolClient, event: ShopEvent): Promise<Facts> {
  const credit = await c.query("select creator, cents from ledger where order_id = $1 and kind = 'credit'", [event.orderId]);
  const sale = await c.query(
    `select 1 from events e join jobs j using (event_id) where e.order_id = $1 and e.payload->>'type' = 'sale' and j.state = 'done'`,
    [event.orderId],
  );
  let codeOwner: string | null = null;
  const rateBps = new Map<string, number>();
  if (event.type === "sale") {
    if (event.code) codeOwner = (await c.query("select creator from codes where code = $1", [event.code])).rows[0]?.creator ?? null;
    for (const r of (await c.query("select creator, rate_bps from rates where campaign = $1", [event.campaign])).rows)
      rateBps.set(r.creator, r.rate_bps);
  }
  return {
    codeOwner,
    rateBps,
    credit: credit.rows[0] ? { creator: credit.rows[0].creator, commissionCents: credit.rows[0].cents } : null,
    saleSeen: (sale.rowCount ?? 0) > 0,
  };
}

// Money, job state and trace change in one transaction; a crash anywhere in it leaves none of them.
export async function settle(
  pool: pg.Pool,
  job: Job,
  timing: Timing = TIMING,
  beforeCommit: () => Promise<void> = async () => {},
): Promise<Decision | { kind: "dead"; why: string }> {
  const parsed = parseEvent(job.payload);
  return tx(pool, async (c) => {
    const held = await c.query("select 1 from jobs where id = $1 and state = 'running' and attempts = $2 for update", [
      job.id,
      job.attempts,
    ]);
    if (!held.rowCount) return { kind: "nothing" as const, why: "another worker owns this job now" };
    const decision: Decision = parsed.ok
      ? decide(parsed.value, await facts(c, parsed.value))
      : { kind: "retry", why: parsed.error };
    if (decision.kind === "retry") {
      const dead = job.attempts >= MAX_ATTEMPTS;
      const wait = timing.backoffMs * 2 ** (job.attempts - 1);
      await c.query(
        `update jobs set state = $2, run_at = clock_timestamp() + ($3 || ' milliseconds')::interval, lease_until = null, last_error = $4 where id = $1`,
        [job.id, dead ? "dead" : "ready", wait, decision.why],
      );
      await note(
        c,
        job.order_id,
        dead ? `${decision.why}. Set aside after ${job.attempts} attempts` : `${decision.why}. Trying again in ${wait / 1000} s`,
      );
      return dead ? { kind: "dead" as const, why: decision.why } : decision;
    }
    if (decision.kind === "credit" || decision.kind === "reverse") {
      await c.query("insert into ledger (order_id, kind, creator, cents) values ($1,$2,$3,$4) on conflict do nothing", [
        job.order_id,
        decision.kind,
        decision.creator,
        decision.commissionCents,
      ]);
    }
    await note(c, job.order_id, decision.why);
    await c.query("update jobs set state = 'done', lease_until = null, last_error = null where id = $1", [job.id]);
    if (decision.kind !== "nothing") await beforeCommit();
    return decision;
  });
}

export async function replayDead(pool: pg.Pool): Promise<number> {
  return tx(pool, async (c) => {
    // Events that can never parse stay set aside: replaying them would only fail again.
    const r = await c.query(
      `update jobs j set state = 'ready', attempts = 0, run_at = clock_timestamp(), last_error = null
       from events e where e.event_id = j.event_id and j.state = 'dead' and j.attempts > 0 returning e.order_id`,
    );
    for (const row of r.rows) await note(c, row.order_id, "put back in the queue by an operator");
    return r.rowCount ?? 0;
  });
}
