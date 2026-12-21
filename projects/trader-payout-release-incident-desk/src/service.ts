import type { PGlite } from "@electric-sql/pglite";
import { openDb } from "./db.ts";

export class HttpError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export type Incident = {
  id: number;
  severity: "page" | "ticket";
  title: string;
  openedAt: number;
  firstFailureAt: number;
  mitigatedAt: number | null;
  resolvedAt: number | null;
  status: "open" | "mitigated" | "resolved";
  timeline: { t: number; event: string }[];
};
export type Candidate = { build: string; percent: number; defect: boolean };
export const SLO_TARGET = 0.99;
export const PAGE_BURN = 14.4;
export const GATE_MIN_SAMPLES = 3;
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
  private payoutSeq = 0;
  private buildSeq = 1;
  stable = "v1";
  candidate: Candidate | null = null;
  releases: { t: number; event: string }[] = [];
  incidents: Incident[] = [];
  byBuild: Record<string, { ok: number; fail: number }> = {};
  firstFailureAt: number | null = null;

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
    const build = this.pickBuild();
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
      const p = await tx.query<Row>("insert into payouts (account_id, idem_key, amount_cents, build) values ($1,$2,$3,$4) returning id", [accountId, idemKey, amountCents, build]);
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
    const due = await this.db.query<Row>("select o.id, o.payout_id, o.attempts, p.build from outbox o join payouts p on p.id = o.payout_id where o.state = 'pending' and o.next_at <= $1 order by o.id", [this.now]);
    const summary = { delivered: 0, failed: 0, dead: 0 };
    for (const o of due.rows) {
      const payoutId = n(o.payout_id);
      this.metrics.deliveries++;
      try {
        this.callGateway(payoutId, String(o.build));
        await this.db.transaction(async (tx) => {
          await tx.query("update outbox set state = 'sent' where id = $1", [o.id]);
          await tx.query("update payouts set status = 'paid' where id = $1", [payoutId]);
        });
        this.stat(String(o.build)).ok++;
        summary.delivered++;
        this.trace("delivered", `payout ${payoutId} build ${o.build}`);
      } catch {
        this.metrics.deliveryFailures++;
        this.stat(String(o.build)).fail++;
        this.firstFailureAt ??= this.now;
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
        this.trace(dead ? "dead-letter" : "retry-scheduled", `payout ${payoutId} build ${o.build} attempt ${attempts}`);
      }
    }
    await this.evaluateAlerts();
    return summary;
  }

  private callGateway(payoutId: number, build: string) {
    this.gatewayCalls++;
    if (this.candidate?.defect && build === this.candidate.build) throw new Error("gateway rejected payload from the candidate build");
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
    const target = SLO_TARGET;
    const availability = deliveries ? 1 - deliveryFailures / deliveries : 1;
    return {
      ...this.metrics,
      outbox: { pending: by.pending ?? 0, sent: by.sent ?? 0, dead: by.dead ?? 0 },
      deliverySuccessRatio: Number(availability.toFixed(4)),
      sloTarget: target,
      burnRate: Number(((1 - availability) / (1 - target)).toFixed(2)),
      byBuild: this.byBuild,
      gateway: { mode: this.gatewayMode, calls: this.gatewayCalls, uniquePayoutsPaid: this.gatewayPaid.size, duplicateCalls: this.gatewayDuplicates },
    };
  }

  async traffic(accountId: number, count: number) {
    const batch = this.payoutSeq;
    let created = 0;
    for (let i = 0; i < count; i++) {
      await this.requestPayout(accountId, 1000, `traffic-${batch}-${i}`);
      created++;
    }
    const delivery = await this.dispatch();
    return { created, delivery };
  }

  private stat(build: string) {
    return (this.byBuild[build] ??= { ok: 0, fail: 0 });
  }

  private pickBuild(): string {
    const c = this.candidate;
    const slot = this.payoutSeq++ % 10;
    return c && slot < c.percent / 10 ? c.build : this.stable;
  }

  async startCanary(defect: boolean, percent = 30) {
    if (this.candidate) throw new HttpError(409, "a canary is already running");
    const build = `v${++this.buildSeq}`;
    this.candidate = { build, percent: Math.min(Math.max(percent, 10), 100), defect };
    this.releases.push({ t: this.now, event: `canary ${build} started at ${this.candidate.percent}% of payouts` });
    this.trace("release", `canary ${build} at ${this.candidate.percent}%`);
    return this.candidate;
  }

  async gate() {
    const c = this.candidate;
    if (!c) throw new HttpError(409, "no canary is running");
    const s = this.byBuild[c.build] ?? { ok: 0, fail: 0 };
    const samples = s.ok + s.fail;
    if (samples < GATE_MIN_SAMPLES) return { build: c.build, decision: "wait" as const, samples, ok: s.ok, fail: s.fail, reason: `need ${GATE_MIN_SAMPLES} delivery attempts on the canary, have ${samples}` };
    const ratio = s.ok / samples;
    if (ratio >= SLO_TARGET) return { build: c.build, decision: "promote" as const, samples, ok: s.ok, fail: s.fail, reason: `canary success ${(ratio * 100).toFixed(1)}% meets the ${SLO_TARGET * 100}% objective` };
    return { build: c.build, decision: "rollback" as const, samples, ok: s.ok, fail: s.fail, reason: `canary success ${(ratio * 100).toFixed(1)}% is below the ${SLO_TARGET * 100}% objective` };
  }

  async promote() {
    const g = await this.gate();
    if (g.decision !== "promote") throw new HttpError(409, `promotion refused: ${g.reason}`);
    this.stable = g.build;
    this.candidate = null;
    this.releases.push({ t: this.now, event: `${g.build} promoted to all payouts` });
    this.trace("release", `${g.build} promoted`);
    return { stable: this.stable };
  }

  async rollback(reason: string) {
    const c = this.candidate;
    if (!c) throw new HttpError(409, "no canary is running");
    const moved = await this.db.query<Row>("update payouts set build = $1 where build = $2 and status <> 'paid' returning id", [this.stable, c.build]);
    this.candidate = null;
    this.releases.push({ t: this.now, event: `${c.build} rolled back (${reason}); ${moved.rows.length} unpaid payouts moved to ${this.stable}` });
    this.trace("release", `${c.build} rolled back`);
    for (const i of this.incidents) if (i.status === "open") this.note(i, `mitigation: ${c.build} rolled back, ${moved.rows.length} payouts moved to ${this.stable}`, true);
    return { stable: this.stable, movedPayouts: moved.rows.length };
  }

  async autoRollout() {
    const g = await this.gate();
    if (g.decision === "rollback") await this.rollback("gate failed");
    else if (g.decision === "promote") await this.promote();
    return g;
  }

  private note(i: Incident, event: string, mitigation = false) {
    i.timeline.push({ t: this.now, event });
    if (mitigation && i.mitigatedAt === null) {
      i.mitigatedAt = this.now;
      i.status = "mitigated";
    }
  }

  async evaluateAlerts() {
    const m = await this.slo();
    const open = this.incidents.find((i) => i.status !== "resolved");
    if (m.burnRate >= PAGE_BURN && !open) {
      const i: Incident = {
        id: this.incidents.length + 1,
        severity: "page",
        title: `payout delivery burning the error budget ${m.burnRate}x`,
        openedAt: this.now,
        firstFailureAt: this.firstFailureAt ?? this.now,
        mitigatedAt: null,
        resolvedAt: null,
        status: "open",
        timeline: [],
      };
      this.note(i, `page fired: burn rate ${m.burnRate} (threshold ${PAGE_BURN}), success ${m.deliverySuccessRatio}`);
      this.incidents.push(i);
      this.trace("incident", `#${i.id} opened`);
    } else if (open && m.gateway.mode === "up" && open.status === "open" && !this.candidate && m.outbox.dead === 0 && m.outbox.pending === 0) {
      this.note(open, "mitigation: deliveries healthy again", true);
    }
    return this.incidents;
  }

  async runbook() {
    const m = await this.slo();
    const i = this.incidents.find((x) => x.status !== "resolved") ?? this.incidents.at(-1);
    const impacted = await this.db.query<Row>("select build, count(*) as c from payouts where status <> 'paid' group by build");
    const builds = Object.fromEntries(impacted.rows.map((r) => [String(r.build), n(r.c)]));
    const mitigated = !!i && i.status !== "open";
    return {
      incident: i ?? null,
      steps: [
        { step: "Confirm the page and find the blast radius", done: !!i, detail: i ? `unpaid payouts by build: ${JSON.stringify(builds)}; failures by build: ${JSON.stringify(m.byBuild)}` : "no page has fired" },
        { step: "Mitigate: roll back the canary or restore the gateway", done: mitigated, detail: this.candidate ? `canary ${this.candidate.build} still running` : `stable is ${this.stable}; gateway ${m.gateway.mode}` },
        { step: "Replay dead letters", done: mitigated && m.outbox.dead === 0, detail: `${m.outbox.dead} dead, ${m.outbox.pending} pending` },
        { step: "Verify the ledger invariants", done: (await this.checks()).every((c) => c.ok), detail: "four checks over ledger and gateway" },
        { step: "Resolve and write the postmortem", done: i?.status === "resolved", detail: i ? `incident #${i.id} ${i.status}` : "-" },
      ],
    };
  }

  async resolve() {
    const i = this.incidents.find((x) => x.status !== "resolved");
    if (!i) throw new HttpError(409, "no open incident");
    const m = await this.slo();
    if (this.candidate) throw new HttpError(409, "cannot resolve while a canary is running");
    if (m.outbox.dead > 0 || m.outbox.pending > 0) throw new HttpError(409, `cannot resolve: ${m.outbox.dead} dead and ${m.outbox.pending} pending payouts remain`);
    if (!(await this.checks()).every((c) => c.ok)) throw new HttpError(409, "cannot resolve: a ledger invariant fails");
    if (i.mitigatedAt === null) this.note(i, "mitigation: deliveries healthy again", true);
    i.resolvedAt = this.now;
    i.status = "resolved";
    this.note(i, "resolved: queue empty, invariants pass");
    return {
      incident: i,
      postmortem: {
        timeToDetectSeconds: i.openedAt - i.firstFailureAt,
        timeToMitigateSeconds: (i.mitigatedAt ?? i.openedAt) - i.openedAt,
        timeToResolveSeconds: i.resolvedAt - i.openedAt,
        lostPayouts: 0,
        duplicatePayments: this.gatewayDuplicates > 0 && [...this.gatewayPaid.values()].some((v) => v > 1) ? 1 : 0,
        action: "keep the canary gate; add a replay check before promotion",
      },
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
