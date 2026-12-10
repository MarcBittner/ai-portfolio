import { createHmac, timingSafeEqual } from "node:crypto";
import type { PGlite } from "@electric-sql/pglite";

// Published on purpose: the demo signs its own sample webhooks with it.
export const WEBHOOK_SECRET = "demo-secret-not-private";
export const MAX_ATTEMPTS = 5;
const LEASE_SECONDS = 30;

export const MERCHANT_RECORDS: Record<string, string> = { "Juniper Supply Co": "CA-4471-0098" };

export type BillingEvent = {
  id: string;
  type: "billing.period.closed";
  merchant: string;
  state: string;
  period: string;
  tax_cents: number;
  tax_id: string;
};

export type Fault = "down" | "lost_reply" | "crash";

export type Filing = {
  id: number;
  merchant: string;
  state: string;
  period: string;
  tax_cents: number;
  tax_id: string;
  status: "queued" | "working" | "filed" | "dead";
  attempts: number;
  run_after: number;
  lease_until: number | null;
  last_error: string | null;
  confirmation: string | null;
  needs_amendment: boolean;
};

export function sign(body: string): string {
  return createHmac("sha256", WEBHOOK_SECRET).update(body).digest("hex");
}

function signatureOk(body: string, signature: string): boolean {
  const expected = Buffer.from(sign(body));
  const given = Buffer.from(signature);
  return expected.length === given.length && timingSafeEqual(expected, given);
}

function parseEvent(body: string): BillingEvent | null {
  let e: any;
  try {
    e = JSON.parse(body);
  } catch {
    return null;
  }
  const text = (v: unknown) => typeof v === "string" && v.length > 0 && v.length <= 80;
  const ok =
    e?.type === "billing.period.closed" &&
    [e.id, e.merchant, e.state, e.period, e.tax_id].every(text) &&
    Number.isInteger(e.tax_cents) && e.tax_cents >= 0 && e.tax_cents <= 2_000_000_000;
  return ok ? (e as BillingEvent) : null;
}

export class Engine {
  db: PGlite;
  safe: boolean;
  clock = 0;
  faults: Fault[] = [];
  private naiveSeq = 0;

  constructor(db: PGlite, safe = true) {
    this.db = db;
    this.safe = safe;
  }

  async log(actor: string, event: string, detail: string): Promise<void> {
    await this.db.query("insert into trace (at, actor, event, detail) values ($1,$2,$3,$4)", [this.clock, actor, event, detail]);
  }

  async receive(body: string, signature: string): Promise<{ status: number; result: string }> {
    if (!signatureOk(body, signature)) {
      await this.log("webhook", "rejected", "bad signature");
      return { status: 401, result: "bad signature" };
    }
    const e = parseEvent(body);
    if (!e) {
      await this.log("webhook", "rejected", "not a valid billing event");
      return { status: 400, result: "invalid event" };
    }
    const business = `${e.merchant}|${e.state}|${e.period}`;
    const unique = this.safe ? "" : `#${++this.naiveSeq}`;

    // Inbox row and queued filing commit together, so a crash between them cannot lose the filing.
    const result = await this.db.transaction(async (tx) => {
      const seen = await tx.query(
        "insert into webhook_inbox (dedupe_key, event_id, received_at) values ($1,$2,$3) on conflict do nothing returning 1",
        [e.id + unique, e.id, this.clock],
      );
      if (seen.rows.length === 0) return "duplicate delivery";
      const queued = await tx.query(
        `insert into filings (dedupe_key, merchant, state, period, tax_cents, tax_id, run_after)
         values ($1,$2,$3,$4,$5,$6,$7) on conflict (dedupe_key) do nothing returning id`,
        [business + unique, e.merchant, e.state, e.period, e.tax_cents, e.tax_id, this.clock],
      );
      if (queued.rows.length > 0) return "queued";
      const changed = await tx.query(
        "update filings set needs_amendment = true where dedupe_key = $1 and tax_cents <> $2 returning id",
        [business, e.tax_cents],
      );
      return changed.rows.length > 0 ? "amount changed: flagged for amendment" : "period already has a filing";
    });
    await this.log("webhook", result, `${e.id} · ${e.state} ${e.period}`);
    return { status: 200, result };
  }

  private async claim(): Promise<Filing | null> {
    const r = await this.db.query<Filing>(
      `update filings set status = 'working', attempts = attempts + 1, lease_until = $1 + ${LEASE_SECONDS}
       where id = (select id from filings
                   where (status = 'queued' and run_after <= $1) or (status = 'working' and lease_until <= $1)
                   order by id limit 1 for update skip locked)
       returning *`,
      [this.clock],
    );
    return r.rows[0] ?? null;
  }

  /** The simulated tax authority. It honours an idempotency key the way a payment API does. */
  private async submit(f: Filing): Promise<string> {
    const fault = this.faults.shift();
    if (fault === "down") throw new Transient("authority returned 503");
    if (!/^[A-Z]{2}-\d{4}-\d{4}$/.test(f.tax_id)) throw new Permanent(`authority rejected tax id "${f.tax_id}": expected format AA-0000-0000`);
    const key = this.safe ? `${f.merchant}|${f.state}|${f.period}` : null;
    const inserted = await this.db.query<{ confirmation: number }>(
      `insert into authority_returns (idempotency_key, merchant, state, period, tax_cents) values ($1,$2,$3,$4,$5)
       on conflict (idempotency_key) do nothing returning confirmation`,
      [key, f.merchant, f.state, f.period, f.tax_cents],
    );
    const row =
      inserted.rows[0] ??
      (await this.db.query<{ confirmation: number }>("select confirmation from authority_returns where idempotency_key = $1", [key])).rows[0];
    const confirmation = `TX-${String(row.confirmation).padStart(5, "0")}`;
    await this.log("authority", inserted.rows.length ? "return accepted" : "same key: returned original receipt", confirmation);
    if (fault === "lost_reply") throw new Transient("timed out waiting for the reply");
    if (fault === "crash") throw new Crash();
    return confirmation;
  }

  async step(): Promise<boolean> {
    const f = await this.claim();
    if (!f) return false;
    await this.log("worker", "claimed", `filing ${f.id}, attempt ${f.attempts}`);
    try {
      const confirmation = await this.submit(f);
      await this.db.query("update filings set status = 'filed', confirmation = $2, last_error = null, lease_until = null where id = $1", [f.id, confirmation]);
      await this.log("worker", "filed", `filing ${f.id} · ${confirmation}`);
    } catch (err) {
      if (err instanceof Crash) {
        await this.log("worker", "process crashed", `filing ${f.id} left leased for ${LEASE_SECONDS}s`);
      } else if (err instanceof Transient && f.attempts < MAX_ATTEMPTS) {
        const wait = 2 ** f.attempts;
        await this.db.query("update filings set status = 'queued', run_after = $2, last_error = $3, lease_until = null where id = $1", [f.id, this.clock + wait, err.message]);
        await this.log("worker", "retry scheduled", `${err.message}; again in ${wait}s`);
      } else if (err instanceof Transient || err instanceof Permanent) {
        await this.db.query("update filings set status = 'dead', last_error = $2, lease_until = null where id = $1", [f.id, err.message]);
        await this.log("worker", "dead-lettered", err.message);
      } else {
        throw err;
      }
    }
    return true;
  }

  /** Runs the queue to rest, jumping the simulated clock to the next retry or lease expiry. */
  async drain(): Promise<void> {
    for (let i = 0; i < 50; i++) {
      if (await this.step()) continue;
      const next = await this.db.query<{ at: number | null }>(
        "select min(case when status = 'queued' then run_after else lease_until end)::int as at from filings where status in ('queued','working')",
      );
      const at = next.rows[0]?.at;
      if (at === null || at === undefined) return;
      this.clock = at;
    }
  }

  async filings(): Promise<Filing[]> {
    return (await this.db.query<Filing>("select * from filings order by id")).rows;
  }

  async returnsAtAuthority(): Promise<number> {
    return (await this.db.query<{ n: number }>("select count(*)::int as n from authority_returns")).rows[0].n;
  }
}

class Transient extends Error {}
class Permanent extends Error {}
class Crash extends Error {}
