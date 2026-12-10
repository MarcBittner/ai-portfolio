import type { PGlite } from "@electric-sql/pglite";
import { Crash, Permanent, Transient } from "./errors.ts";
import { Providers } from "./providers.ts";
import { premiumCents, validate, type QuoteInput } from "./rating.ts";

const VISIBILITY_SECONDS = 30;
const MAX_DELIVERIES = 5;

type Event = { id: number; topic: string; payload: any; deliveries: number };

/**
 * The flow before the migration: four services chained by events on an at-least-once bus.
 * Each consumer does its side effect and publishes the next event; nobody owns the whole bind.
 */
export class EventChain {
  db: PGlite;
  p: Providers;
  clock = 0;

  constructor(db: PGlite) {
    this.db = db;
    this.p = new Providers(db, (a, e, d) => this.log(a, e, d));
  }

  async log(actor: string, event: string, detail: string): Promise<void> {
    await this.db.query("insert into trace (at, actor, event, detail) values ($1,$2,$3,$4)", [this.clock, actor, event, detail]);
  }

  async publish(topic: string, payload: object): Promise<void> {
    await this.db.query("insert into bus (topic, payload, run_after) values ($1,$2,$3)", [topic, JSON.stringify(payload), this.clock]);
    await this.log("bus", "published", topic);
  }

  async request(input: QuoteInput): Promise<void> {
    await this.publish("quote.requested", { input });
  }

  private async handle(ev: Event): Promise<void> {
    const m = ev.payload;
    switch (ev.topic) {
      case "quote.requested": {
        const why = validate(m.input);
        if (why) throw new Permanent(why);
        return this.publish("quote.rated", { ...m, quote_ref: `Q-${String(ev.id).padStart(4, "0")}`, premium_cents: premiumCents(m.input) });
      }
      case "quote.rated":
        return this.publish("payment.captured", { ...m, charge_id: await this.p.charge(null, m.quote_ref, m.premium_cents) });
      case "payment.captured":
        return this.publish("policy.issued", { ...m, policy_id: await this.p.issue(null, m.quote_ref, m.premium_cents) });
      case "policy.issued":
        await this.p.certificate(null, m.policy_id);
    }
  }

  private async claim(): Promise<Event | null> {
    const r = await this.db.query<Event>(
      `update bus set status = 'delivering', deliveries = deliveries + 1
       where id = (select id from bus where status = 'ready' and run_after <= $1 order by id limit 1)
       returning id, topic, payload, deliveries`,
      [this.clock],
    );
    return r.rows[0] ?? null;
  }

  async step(): Promise<boolean> {
    const ev = await this.claim();
    if (!ev) return false;
    try {
      await this.handle(ev);
      await this.db.query("update bus set status = 'done' where id = $1", [ev.id]);
      await this.log("consumer", `handled ${ev.topic}`, `event ${ev.id}, delivery ${ev.deliveries}`);
    } catch (err) {
      if (err instanceof Crash) {
        await this.db.query("update bus set status = 'ready', run_after = $2 where id = $1", [ev.id, this.clock + VISIBILITY_SECONDS]);
        await this.log("consumer", "crashed before ack", `${ev.topic}: the bus redelivers it in ${VISIBILITY_SECONDS}s`);
      } else if (err instanceof Transient && ev.deliveries < MAX_DELIVERIES) {
        const wait = 2 ** ev.deliveries;
        await this.db.query("update bus set status = 'ready', run_after = $2, error = $3 where id = $1", [ev.id, this.clock + wait, err.message]);
        await this.log("consumer", "nack", `${ev.topic}: ${err.message}; redelivery in ${wait}s`);
      } else if (err instanceof Transient || err instanceof Permanent) {
        await this.db.query("update bus set status = 'dead', error = $2 where id = $1", [ev.id, err.message]);
        await this.log("bus", "dead-lettered", `${ev.topic}: ${err.message}`);
      } else {
        throw err;
      }
    }
    return true;
  }

  async drain(): Promise<void> {
    for (let i = 0; i < 100; i++) {
      if (await this.step()) continue;
      const next = await this.db.query<{ at: number | null }>("select min(run_after)::int as at from bus where status = 'ready'");
      const at = next.rows[0]?.at;
      if (at === null || at === undefined) return;
      this.clock = Math.max(this.clock, at);
    }
  }
}
