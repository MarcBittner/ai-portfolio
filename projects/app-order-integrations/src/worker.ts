import type pg from "pg";
import { SERVICES, tx, type Service } from "./db.js";
import { enqueue, followUps } from "./orders.js";
import { Refused, type Send } from "./outside.js";

export interface Timing {
  leaseMs: number;
  backoffMs: number;
  maxBackoffMs: number;
  pauseMs: number;
}

const DEFAULTS: Timing = { leaseMs: 10_000, backoffMs: 500, maxBackoffMs: 4000, pauseMs: 3000 };
const BATCH = 8;
const TRIP_AFTER = 3;

interface Job {
  id: number;
  order_id: number;
  service: Service;
  action: string;
  attempts: number;
  email: string;
}

export class Worker {
  timing: Timing;
  private health = new Map<Service, { failures: number; pausedUntil: number }>();
  private busy = new Set<Service>();
  private timer?: NodeJS.Timeout;

  constructor(private pool: pg.Pool, private send: Send, timing: Partial<Timing> = {}) {
    this.timing = { ...DEFAULTS, ...timing };
    this.reset();
  }

  reset() {
    for (const s of SERVICES) this.health.set(s, { failures: 0, pausedUntil: 0 });
  }

  paused(service: Service) {
    return this.health.get(service)!.failures >= TRIP_AFTER;
  }

  start(everyMs = 150) {
    this.timer = setInterval(() => void this.tick().catch((e) => console.error("worker:", e.message)), everyMs);
  }

  stop() {
    clearInterval(this.timer);
  }

  /** One pass over every service. Services run independently, so a slow one does not hold up the others. */
  async tick() {
    await Promise.all(SERVICES.map((s) => this.drain(s)));
  }

  private async drain(service: Service) {
    const h = this.health.get(service)!;
    if (this.busy.has(service) || Date.now() < h.pausedUntil) return;
    this.busy.add(service);
    try {
      const jobs = await this.claim(service, this.paused(service) ? 1 : BATCH);
      await Promise.all(jobs.map((j) => this.run(j)));
    } finally {
      this.busy.delete(service);
    }
  }

  /** `sending` rows whose lease ran out (the process died mid-call) are claimed again under the same key. */
  private async claim(service: Service, limit: number): Promise<Job[]> {
    const { rows } = await this.pool.query(
      `with due as (
         select id from deliveries
         where service = $1 and state in ('waiting','sending') and next_at <= clock_timestamp()
         order by next_at, id limit $2 for update skip locked)
       update deliveries d set state = 'sending', attempts = d.attempts + 1,
              next_at = clock_timestamp() + make_interval(secs => $3)
       from due, orders o where d.id = due.id and o.id = d.order_id
       returning d.id, d.order_id, d.service, d.action, d.attempts, o.email`,
      [service, limit, this.timing.leaseMs / 1000]);
    return rows;
  }

  private async run(job: Job) {
    const h = this.health.get(job.service)!;
    try {
      await this.send({ service: job.service, action: job.action, orderId: job.order_id, email: job.email, idemKey: `delivery-${job.id}` });
    } catch (e) {
      const message = (e as Error).message;
      if (e instanceof Refused) {
        // The vendor understood and said no: retrying the same request cannot help, a person has to.
        await this.pool.query("update deliveries set state = 'needs_fix', last_error = $2 where id = $1", [job.id, message]);
        return;
      }
      h.failures += 1;
      if (h.failures >= TRIP_AFTER) h.pausedUntil = Date.now() + this.timing.pauseMs;
      const wait = Math.min(this.timing.maxBackoffMs, this.timing.backoffMs * 2 ** (job.attempts - 1));
      await this.settle(job, "waiting", message, wait);
      return;
    }
    h.failures = 0;
    h.pausedUntil = 0;
    await this.settle(job, "done", null, 0);
  }

  private async settle(job: Job, state: "waiting" | "done", error: string | null, waitMs: number) {
    await tx(this.pool, async (c) => {
      const order = (await c.query("select status from orders where id = $1 for update", [job.order_id])).rows[0];
      if (!order) return;
      const cancelled = order.status === "cancelled";
      // A failed charge call may still have charged, so it is retried even after a cancel, then refunded.
      const next = state === "waiting" && cancelled && job.service !== "payments" ? "skipped" : state;
      await c.query("update deliveries set state = $2, last_error = $3, next_at = clock_timestamp() + make_interval(secs => $4) where id = $1",
        [job.id, next, error, waitMs / 1000]);
      if (next !== "done" || job.action !== "charge") return;
      if (cancelled) await enqueue(c, job.order_id, [["payments", "refund"]]);
      else await followUps(c, job.order_id);
    });
  }
}
