export type Carrier = "fastlane" | "steady" | "lostack" | "flaky-down" | "strict-customs";
export type JobState = "pending" | "done" | "dead";

export interface Order {
  id: string;
  carrier: Carrier;
  destination: string;
  hsCode: string;
  valueUsd: number;
}

export interface Job {
  id: string;
  orderId: string;
  idempotencyKey: string;
  state: JobState;
  attempts: number;
  nextAt: number;
  lastError?: string;
  bookingRef?: string;
  hsCode: string;
}

export interface Attempt {
  jobId: string;
  n: number;
  at: number;
  outcome: "booked" | "retry" | "dead" | "dedup";
  detail: string;
}

export interface TrackingEvent {
  eventId: string;
  seq: number;
  status: string;
  at: string;
}

export interface TrackingDoc {
  shipmentId: string;
  status: string;
  lastSeq: number;
  events: TrackingEvent[];
}

export const MAX_ATTEMPTS = 5;
export const BASE_DELAY_MS = 2000;

export const SAMPLE_ORDERS: Order[] = [
  { id: "SO-1001", carrier: "steady", destination: "DE", hsCode: "6109.10", valueUsd: 84 },
  { id: "SO-1002", carrier: "fastlane", destination: "GB", hsCode: "8517.62", valueUsd: 310 },
  { id: "SO-1003", carrier: "lostack", destination: "CA", hsCode: "4202.22", valueUsd: 129 },
  { id: "SO-1004", carrier: "flaky-down", destination: "FR", hsCode: "9503.00", valueUsd: 56 },
  { id: "SO-1005", carrier: "strict-customs", destination: "AU", hsCode: "61", valueUsd: 72 },
];

type CarrierReply = { ok: true; ref: string } | { ok: false; status: number; retryable: boolean; message: string };

export function backoff(attempt: number): number {
  return BASE_DELAY_MS * 2 ** (attempt - 1);
}

/** Stand-in for a carrier booking API; it dedupes on the idempotency key like a real one should. */
class CarrierSim {
  private bookings = new Map<string, string>();
  private calls = new Map<string, number>();
  duplicatesPrevented = 0;

  book(order: Order, hsCode: string, key: string): CarrierReply {
    const n = (this.calls.get(key) ?? 0) + 1;
    this.calls.set(key, n);
    const existing = this.bookings.get(key);
    if (existing) {
      this.duplicatesPrevented++;
      return { ok: true, ref: existing };
    }
    const create = () => {
      const ref = `BK-${order.id.slice(3)}-${this.bookings.size + 1}`;
      this.bookings.set(key, ref);
      return ref;
    };
    switch (order.carrier) {
      case "steady":
        return { ok: true, ref: create() };
      case "fastlane":
        return n <= 2 ? { ok: false, status: 503, retryable: true, message: "503 carrier overloaded" } : { ok: true, ref: create() };
      case "lostack":
        if (n === 1) {
          create();
          return { ok: false, status: 504, retryable: true, message: "504 timeout after the carrier booked it" };
        }
        return { ok: true, ref: this.bookings.get(key)! };
      case "flaky-down":
        return { ok: false, status: 503, retryable: true, message: "503 carrier unreachable" };
      case "strict-customs":
        return /^\d{4}\.\d{2}$/.test(hsCode)
          ? { ok: true, ref: create() }
          : { ok: false, status: 422, retryable: false, message: `422 HS code "${hsCode}" must have six digits (NNNN.NN)` };
    }
  }
}

export class Platform {
  now = 0;
  orders = new Map<string, Order>();
  jobs = new Map<string, Job>();
  attempts: Attempt[] = [];
  private keys = new Map<string, string>();
  private carrier = new CarrierSim();
  tracking = new Map<string, TrackingDoc>();
  private seenEvents = new Set<string>();
  analytics: { shipmentId: string; carrier: Carrier; status: string; eventId: string }[] = [];
  webhookDuplicates = 0;

  /** Order intake: one job per idempotency key, whatever number of times the OMS retries the webhook. */
  intake(order: Order, idempotencyKey: string): { job: Job; duplicate: boolean } {
    const known = this.keys.get(idempotencyKey);
    if (known) {
      this.webhookDuplicates++;
      return { job: this.jobs.get(known)!, duplicate: true };
    }
    this.orders.set(order.id, order);
    const job: Job = {
      id: `J-${this.jobs.size + 1}`,
      orderId: order.id,
      idempotencyKey,
      state: "pending",
      attempts: 0,
      nextAt: this.now,
      hsCode: order.hsCode,
    };
    this.jobs.set(job.id, job);
    this.keys.set(idempotencyKey, job.id);
    return { job, duplicate: false };
  }

  private run(job: Job): void {
    const order = this.orders.get(job.orderId)!;
    job.attempts++;
    const r = this.carrier.book(order, job.hsCode, job.idempotencyKey);
    const rec = (outcome: Attempt["outcome"], detail: string) =>
      this.attempts.push({ jobId: job.id, n: job.attempts, at: this.now, outcome, detail });
    if (r.ok) {
      job.state = "done";
      job.bookingRef = r.ref;
      job.lastError = undefined;
      rec("booked", `booked ${r.ref}`);
      this.record(job.orderId, order.carrier, "booked", `book-${job.id}`);
      return;
    }
    job.lastError = r.message;
    if (!r.retryable || job.attempts >= MAX_ATTEMPTS) {
      job.state = "dead";
      rec("dead", r.retryable ? `${r.message}; gave up after ${job.attempts} attempts` : `${r.message}; not retryable`);
      return;
    }
    job.nextAt = this.now + backoff(job.attempts);
    rec("retry", `${r.message}; retry in ${backoff(job.attempts) / 1000}s`);
  }

  /** Advance the virtual clock until no job is due, running each attempt in time order. */
  drain(): number {
    let ran = 0;
    for (;;) {
      const due = [...this.jobs.values()].filter((j) => j.state === "pending").sort((a, b) => a.nextAt - b.nextAt || a.id.localeCompare(b.id))[0];
      if (!due) return ran;
      this.now = Math.max(this.now, due.nextAt);
      this.run(due);
      ran++;
    }
  }

  /** Move a dead job back to pending; a corrected HS code may be supplied. */
  replay(jobId: string, hsCode?: string): Job {
    const job = this.jobs.get(jobId);
    if (!job || job.state !== "dead") throw new Error("only a dead-lettered job can be replayed");
    if (hsCode) job.hsCode = hsCode;
    job.state = "pending";
    job.attempts = 0;
    job.nextAt = this.now;
    return job;
  }

  /** Tracking events arrive late, twice and out of order; the document only moves forward. */
  trackingEvent(shipmentId: string, ev: TrackingEvent): { applied: boolean; reason: string } {
    if (this.seenEvents.has(ev.eventId)) return { applied: false, reason: "duplicate eventId ignored" };
    this.seenEvents.add(ev.eventId);
    const doc = this.tracking.get(shipmentId) ?? { shipmentId, status: ev.status, lastSeq: 0, events: [] };
    doc.events.push(ev);
    doc.events.sort((a, b) => a.seq - b.seq);
    const newest = doc.events[doc.events.length - 1];
    doc.status = newest.status;
    const late = ev.seq < doc.lastSeq;
    doc.lastSeq = newest.seq;
    this.tracking.set(shipmentId, doc);
    const carrier = this.orders.get(shipmentId)?.carrier ?? "steady";
    this.record(shipmentId, carrier, ev.status, ev.eventId);
    return { applied: true, reason: late ? "late event stored in order; status unchanged" : "status advanced" };
  }

  private record(shipmentId: string, carrier: Carrier, status: string, eventId: string): void {
    this.analytics.push({ shipmentId, carrier, status, eventId });
  }

  /** What the ClickHouse/BigQuery side would answer: events per carrier and status. */
  rollup(): { carrier: string; status: string; events: number }[] {
    const m = new Map<string, number>();
    for (const a of this.analytics) m.set(`${a.carrier}|${a.status}`, (m.get(`${a.carrier}|${a.status}`) ?? 0) + 1);
    return [...m].map(([k, events]) => ({ carrier: k.split("|")[0], status: k.split("|")[1], events })).sort((a, b) => a.carrier.localeCompare(b.carrier) || a.status.localeCompare(b.status));
  }

  snapshot() {
    return {
      now: this.now,
      orders: [...this.orders.values()],
      jobs: [...this.jobs.values()],
      attempts: this.attempts,
      tracking: [...this.tracking.values()],
      rollup: this.rollup(),
      counters: { webhookDuplicates: this.webhookDuplicates, carrierDuplicatesPrevented: this.carrier.duplicatesPrevented },
    };
  }
}
