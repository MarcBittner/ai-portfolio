import type { PGlite } from "@electric-sql/pglite";
import { openDb } from "./db.ts";

export class HttpError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export type GatewayMode = "up" | "down" | "lost-ack";
export const MAX_ATTEMPTS = 3;
export const DAILY_LIMIT_CENTS = 500_000;
const NEXT: Record<string, string> = { applied: "kyc_passed", kyc_passed: "active" };

type Row = Record<string, unknown>;
const n = (v: unknown) => Number(v);

export class PayoutService {
  now = 0;
  gatewayMode: GatewayMode = "up";
  gatewayPaid = new Map<number, number>();
  gatewayCalls = 0;
  gatewayDuplicates = 0;
  log: { t: number; trace: string; event: string; detail: string }[] = [];
  metrics = { requests: 0, overdraftRejects: 0, idempotentReplays: 0, deliveries: 0, deliveryFailures: 0 };
  private traceSeq = 0;

  private db: PGlite;

  private constructor(db: PGlite) {
    this.db = db;
  }

  static async create(): Promise<PayoutService> {
    const s = new PayoutService(await openDb());
    const seed: [string, string, number][] = [
      ["Avery (funded, active)", "active", 100_000],
      ["Blake (small balance, active)", "active", 5_000],
      ["Casey (still onboarding)", "applied", 0],
    ];
    for (const [name, status, funding] of seed) {
      const r = await s.db.query<Row>("insert into accounts (name, status) values ($1, $2) returning id", [name, status]);
      if (funding) await s.fund(n(r.rows[0].id), funding);
    }
    return s;
  }

  trace(event: string, detail: string): string {
    const trace = `tr-${String(++this.traceSeq).padStart(4, "0")}`;
    this.log.push({ t: this.now, trace, event, detail });
    if (this.log.length > 200) this.log.shift();
    return trace;
  }

  private async fund(accountId: number, cents: number) {
    await this.db.transaction(async (tx) => {
      const ref = `fund-${accountId}`;
      await tx.query("insert into entries (account, ref, delta_cents) values ('house', $1, $2)", [ref, -cents]);
      await tx.query("insert into entries (account, ref, delta_cents) values ($1, $2, $3)", [`trader-${accountId}`, ref, cents]);
    });
  }

  async balance(accountId: number): Promise<number> {
    const r = await this.db.query<Row>("select coalesce(sum(delta_cents),0) as b from entries where account = $1", [`trader-${accountId}`]);
    return n(r.rows[0].b);
  }

  async accounts() {
    const r = await this.db.query<Row>("select id, name, status from accounts order by id");
    return Promise.all(r.rows.map(async (a) => ({ id: n(a.id), name: String(a.name), status: String(a.status), balanceCents: await this.balance(n(a.id)) })));
  }

  async advance(accountId: number) {
    const r = await this.db.query<Row>("select status from accounts where id = $1", [accountId]);
    if (!r.rows.length) throw new HttpError(404, "account not found");
    const next = NEXT[String(r.rows[0].status)];
    if (!next) throw new HttpError(409, "account is already active");
    await this.db.query("update accounts set status = $1 where id = $2", [next, accountId]);
    this.trace("onboarding", `account ${accountId} -> ${next}`);
    return { id: accountId, status: next };
  }

  async requestPayout(accountId: number, amountCents: number, idemKey: string, mode: "safe" | "naive" = "safe") {
    if (!Number.isInteger(amountCents) || amountCents <= 0 || amountCents > 10_000_000) throw new HttpError(400, "amountCents must be a positive integer");
    if (!idemKey || idemKey.length > 80) throw new HttpError(400, "Idempotency-Key header is required");
    const acct = await this.db.query<Row>("select status from accounts where id = $1", [accountId]);
    if (!acct.rows.length) throw new HttpError(404, "account not found");
    if (acct.rows[0].status !== "active") throw new HttpError(409, "account must finish onboarding before a payout");
    if (amountCents > DAILY_LIMIT_CENTS) throw new HttpError(422, "above the daily payout limit");

    if (mode === "naive") {
      const bal = await this.balance(accountId);
      if (bal < amountCents) {
        this.metrics.overdraftRejects++;
        throw new HttpError(422, "insufficient balance");
      }
      await new Promise((r) => setImmediate(r));
      return this.post(accountId, amountCents, idemKey, false);
    }
    return this.post(accountId, amountCents, idemKey, true);
  }

  private async post(accountId: number, amountCents: number, idemKey: string, checked: boolean) {
    const out = await this.db.transaction(async (tx) => {
      const prior = await tx.query<Row>("select id, amount_cents, status from payouts where account_id = $1 and idem_key = $2", [accountId, idemKey]);
      if (prior.rows.length) {
        if (n(prior.rows[0].amount_cents) !== amountCents) throw new HttpError(422, "Idempotency-Key was used with a different amount");
        return { replay: true, payout: { id: n(prior.rows[0].id), status: String(prior.rows[0].status), amountCents } };
      }
      if (checked) {
        const b = await tx.query<Row>("select coalesce(sum(delta_cents),0) as b from entries where account = $1", [`trader-${accountId}`]);
        if (n(b.rows[0].b) < amountCents) throw new HttpError(422, "insufficient balance");
      }
      const p = await tx.query<Row>("insert into payouts (account_id, idem_key, amount_cents) values ($1,$2,$3) returning id", [accountId, idemKey, amountCents]);
      const id = n(p.rows[0].id);
      await tx.query("insert into entries (account, ref, delta_cents) values ($1, $2, $3)", [`trader-${accountId}`, `payout-${id}`, -amountCents]);
      await tx.query("insert into entries (account, ref, delta_cents) values ('clearing', $1, $2)", [`payout-${id}`, amountCents]);
      await tx.query("insert into outbox (payout_id) values ($1)", [id]);
      return { replay: false, payout: { id, status: "queued", amountCents } };
    }).catch((e) => {
      if (e instanceof HttpError && e.message === "insufficient balance") this.metrics.overdraftRejects++;
      throw e;
    });
    if (out.replay) this.metrics.idempotentReplays++;
    this.trace(out.replay ? "payout-replay" : "payout-queued", `account ${accountId} payout ${out.payout.id} ${amountCents}c`);
    return out;
  }

  async race(accountId: number, count: number, amountCents: number, mode: "safe" | "naive") {
    const before = await this.balance(accountId);
    const results = await Promise.allSettled(
      Array.from({ length: count }, (_, i) => this.requestPayout(accountId, amountCents, `race-${Date.now()}-${i}`, mode)),
    );
    const accepted = results.filter((r) => r.status === "fulfilled").length;
    const after = await this.balance(accountId);
    return { mode, attempts: count, accepted, rejected: count - accepted, balanceBeforeCents: before, balanceAfterCents: after, overdrawn: after < 0 };
  }

  setGateway(mode: GatewayMode) {
    this.gatewayMode = mode;
    this.trace("gateway", `mode ${mode}`);
  }

  tick(seconds: number) {
    this.now += seconds;
  }

  async dispatch() {
    const due = await this.db.query<Row>("select id, payout_id, attempts from outbox where state = 'pending' and next_at <= $1 order by id", [this.now]);
    const summary = { delivered: 0, failed: 0, dead: 0 };
    for (const o of due.rows) {
      const payoutId = n(o.payout_id);
      this.metrics.deliveries++;
      try {
        this.callGateway(payoutId);
        await this.db.transaction(async (tx) => {
          await tx.query("update outbox set state = 'sent' where id = $1", [o.id]);
          await tx.query("update payouts set status = 'paid' where id = $1", [payoutId]);
        });
        summary.delivered++;
        this.trace("delivered", `payout ${payoutId}`);
      } catch {
        this.metrics.deliveryFailures++;
        const attempts = n(o.attempts) + 1;
        const dead = attempts >= MAX_ATTEMPTS;
        await this.db.query("update outbox set attempts = $1, next_at = $2, state = $3 where id = $4", [
          attempts,
          this.now + 2 ** attempts * 5,
          dead ? "dead" : "pending",
          o.id,
        ]);
        if (dead) {
          await this.db.query("update payouts set status = 'stuck' where id = $1", [payoutId]);
          summary.dead++;
        } else summary.failed++;
        this.trace(dead ? "dead-letter" : "retry-scheduled", `payout ${payoutId} attempt ${attempts}`);
      }
    }
    return summary;
  }

  private callGateway(payoutId: number) {
    this.gatewayCalls++;
    if (this.gatewayMode === "down") throw new Error("gateway unavailable");
    if (this.gatewayPaid.has(payoutId)) this.gatewayDuplicates++;
    else this.gatewayPaid.set(payoutId, 1);
    if (this.gatewayMode === "lost-ack") {
      this.gatewayMode = "up";
      throw new Error("acknowledgement lost");
    }
  }

  async replayDead() {
    const r = await this.db.query<Row>("update outbox set state = 'pending', attempts = 0, next_at = $1 where state = 'dead' returning payout_id", [this.now]);
    for (const row of r.rows) await this.db.query("update payouts set status = 'queued' where id = $1", [row.payout_id]);
    this.trace("replay", `${r.rows.length} dead letters requeued by operator`);
    return { requeued: r.rows.length };
  }

  async outbox() {
    const r = await this.db.query<Row>("select o.id, o.payout_id, o.attempts, o.next_at, o.state, p.status as payout_status from outbox o join payouts p on p.id = o.payout_id order by o.id desc limit 30");
    return r.rows.map((o) => ({ id: n(o.id), payoutId: n(o.payout_id), attempts: n(o.attempts), nextAt: n(o.next_at), state: String(o.state), payoutStatus: String(o.payout_status) }));
  }

  async ledger(accountId: number) {
    const r = await this.db.query<Row>("select ref, delta_cents from entries where account = $1 order by id desc limit 30", [`trader-${accountId}`]);
    return r.rows.map((e) => ({ ref: String(e.ref), deltaCents: n(e.delta_cents) }));
  }

  async slo() {
    const o = await this.db.query<Row>("select state, count(*) as c from outbox group by state");
    const by = Object.fromEntries(o.rows.map((r) => [String(r.state), n(r.c)]));
    const { deliveries, deliveryFailures } = this.metrics;
    const target = 0.99;
    const availability = deliveries ? 1 - deliveryFailures / deliveries : 1;
    return {
      ...this.metrics,
      outbox: { pending: by.pending ?? 0, sent: by.sent ?? 0, dead: by.dead ?? 0 },
      deliverySuccessRatio: Number(availability.toFixed(4)),
      sloTarget: target,
      burnRate: Number(((1 - availability) / (1 - target)).toFixed(2)),
      gateway: { mode: this.gatewayMode, calls: this.gatewayCalls, uniquePayoutsPaid: this.gatewayPaid.size, duplicateCalls: this.gatewayDuplicates },
    };
  }

  async checks() {
    const sum = await this.db.query<Row>("select coalesce(sum(delta_cents),0) as s from entries");
    const neg = await this.db.query<Row>("select account, sum(delta_cents) as b from entries where account like 'trader-%' group by account having sum(delta_cents) < 0");
    const paid = await this.db.query<Row>("select count(*) as c from payouts where status = 'paid'");
    const over = [...this.gatewayPaid.values()].filter((v) => v > 1).length;
    return [
      { name: "ledger lines sum to zero", ok: n(sum.rows[0].s) === 0, detail: `sum ${n(sum.rows[0].s)}` },
      { name: "no trader balance below zero", ok: neg.rows.length === 0, detail: neg.rows.length ? `${neg.rows.length} overdrawn` : "all balances >= 0" },
      { name: "each payout reached the gateway balance once", ok: over === 0, detail: `${this.gatewayDuplicates} redelivered calls absorbed` },
      { name: "paid payouts all known to the gateway", ok: n(paid.rows[0].c) <= this.gatewayPaid.size, detail: `${n(paid.rows[0].c)} paid, ${this.gatewayPaid.size} at gateway` },
    ];
  }
}
