import { randomUUID } from "node:crypto";
import type { PGlite } from "@electric-sql/pglite";
import { Crash, Permanent, Transient } from "./errors.ts";
import { Providers } from "./providers.ts";
import { premiumCents, validate, type QuoteInput } from "./rating.ts";

export type Config = { stableKeys: boolean; retryAll: boolean; compensate: boolean; maxBackoff: number };
export const SAFE: Config = { stableKeys: true, retryAll: false, compensate: true, maxBackoff: 16 };
export const STEPS = ["validate", "rate", "charge", "issue", "certificate"] as const;
export type Step = (typeof STEPS)[number];
export const MAX_ATTEMPTS = 5;
const LEASE_SECONDS = 30;

export type Workflow = {
  id: number;
  idem_key: string;
  input: QuoteInput;
  status: "running" | "completed" | "failed" | "compensated";
  attempts: number;
  run_after: number;
  lease_until: number | null;
  error: string | null;
};

type Results = Record<string, any>;

/**
 * Quote-to-bind as one explicitly orchestrated workflow. Each finished step is written to a journal;
 * a resumed run replays the journal instead of calling anything again, and every side effect carries
 * a key derived from the workflow's idempotency key and the step name.
 */
export class Workflows {
  db: PGlite;
  cfg: Config;
  p: Providers;
  clock = 0;

  constructor(db: PGlite, cfg: Config = SAFE) {
    this.db = db;
    this.cfg = cfg;
    this.p = new Providers(db, (a, e, d) => this.log(a, e, d));
  }

  async log(actor: string, event: string, detail: string): Promise<void> {
    await this.db.query("insert into trace (at, actor, event, detail) values ($1,$2,$3,$4)", [this.clock, actor, event, detail]);
  }

  async start(idemKey: string, input: QuoteInput): Promise<{ id: number; created: boolean }> {
    const ins = await this.db.query<{ id: number }>(
      "insert into workflows (idem_key, input, run_after) values ($1,$2,$3) on conflict (idem_key) do nothing returning id",
      [idemKey, JSON.stringify(input), this.clock],
    );
    if (ins.rows[0]) {
      await this.log("workflow", "started", `workflow ${ins.rows[0].id} · key ${idemKey}`);
      return { id: ins.rows[0].id, created: true };
    }
    const old = (await this.db.query<{ id: number }>("select id from workflows where idem_key = $1", [idemKey])).rows[0];
    await this.log("workflow", "same key: existing workflow returned", `workflow ${old.id} · key ${idemKey}`);
    return { id: old.id, created: false };
  }

  private async claim(): Promise<Workflow | null> {
    const r = await this.db.query<Workflow>(
      `update workflows set attempts = attempts + 1, lease_until = $1 + ${LEASE_SECONDS}
       where id = (select id from workflows
                   where status = 'running' and ((lease_until is null and run_after <= $1) or lease_until <= $1)
                   order by id limit 1 for update skip locked)
       returning *`,
      [this.clock],
    );
    return r.rows[0] ?? null;
  }

  private key(wf: Workflow, step: string): string {
    return this.cfg.stableKeys ? `${wf.idem_key}:${step}` : `${wf.idem_key}:${step}:${randomUUID()}`;
  }

  private async exec(step: Step, wf: Workflow, done: Results): Promise<object> {
    const q = wf.input;
    switch (step) {
      case "validate": {
        const why = validate(q);
        if (why) throw new Permanent(why);
        return { ok: true };
      }
      case "rate":
        return { quote_ref: `Q-${String(wf.id).padStart(4, "0")}`, premium_cents: premiumCents(q) };
      case "charge":
        return { charge_id: await this.p.charge(this.key(wf, "charge"), done.rate.quote_ref, done.rate.premium_cents) };
      case "issue":
        return { policy_id: await this.p.issue(this.key(wf, "issue"), done.rate.quote_ref, done.rate.premium_cents) };
      case "certificate":
        return { certificate_id: await this.p.certificate(this.key(wf, "certificate"), done.issue.policy_id) };
    }
  }

  async step(): Promise<boolean> {
    const wf = await this.claim();
    if (!wf) return false;
    const rows = (await this.db.query<{ step: string; result: object }>("select step, result from journal where wf_id = $1", [wf.id])).rows;
    const done: Results = Object.fromEntries(rows.map((r) => [r.step, r.result]));
    const replayed = STEPS.filter((s) => s in done);
    await this.log(
      "worker",
      "claimed",
      `workflow ${wf.id}, attempt ${wf.attempts}` + (replayed.length ? `; replayed ${replayed.join(", ")} from the journal, no calls made` : ""),
    );
    let tries = wf.attempts;
    let current: Step = STEPS[0];
    try {
      for (const s of STEPS) {
        if (s in done) continue;
        current = s;
        done[s] = await this.exec(s, wf, done);
        await this.db.query("insert into journal (wf_id, step, result, at) values ($1,$2,$3,$4)", [wf.id, s, JSON.stringify(done[s]), this.clock]);
        await this.db.query("update workflows set attempts = 1 where id = $1", [wf.id]);
        tries = 1;
        await this.log("workflow", `step done: ${s}`, `workflow ${wf.id} · ${JSON.stringify(done[s])}`);
      }
      await this.db.query("update workflows set status = 'completed', lease_until = null, error = null where id = $1", [wf.id]);
      await this.log("workflow", "completed", `workflow ${wf.id}`);
    } catch (err) {
      if (err instanceof Crash) {
        await this.log("worker", "process crashed", `${err.message}; workflow ${wf.id} stays leased ${LEASE_SECONDS}s, then any worker resumes it`);
        return true;
      }
      if (!(err instanceof Transient || err instanceof Permanent)) throw err;
      const retryable = err instanceof Transient || this.cfg.retryAll;
      if (retryable && tries < MAX_ATTEMPTS) {
        const wait = Math.min(2 ** tries, this.cfg.maxBackoff);
        await this.db.query("update workflows set run_after = $2, lease_until = null, error = $3 where id = $1", [wf.id, this.clock + wait, err.message]);
        await this.log("worker", "retry scheduled", `${current}: ${err.message}; again in ${wait}s`);
        return true;
      }
      await this.fail(wf, current, err.message, done);
    }
    return true;
  }

  private async fail(wf: Workflow, step: Step, message: string, done: Results): Promise<void> {
    const chargedWithoutPolicy = "charge" in done && !("issue" in done);
    if (chargedWithoutPolicy && this.cfg.compensate) {
      await this.p.refund(done.charge.charge_id);
      await this.db.query("insert into journal (wf_id, step, result, at) values ($1,'refund',$2,$3) on conflict do nothing", [
        wf.id,
        JSON.stringify({ refunded: done.charge.charge_id }),
        this.clock,
      ]);
      await this.db.query("update workflows set status = 'compensated', lease_until = null, error = $2 where id = $1", [wf.id, `${step}: ${message}`]);
      await this.log("workflow", "compensated", `${step} failed (${message}); the charge was refunded`);
      return;
    }
    await this.db.query("update workflows set status = 'failed', lease_until = null, error = $2 where id = $1", [wf.id, `${step}: ${message}`]);
    await this.log("workflow", "failed", `${step}: ${message}` + (chargedWithoutPolicy ? "; customer charged with no policy" : ""));
  }

  /** Runs every workflow to rest, jumping the simulated clock to the next retry or lease expiry. */
  async drain(): Promise<void> {
    for (let i = 0; i < 100; i++) {
      if (await this.step()) continue;
      const next = await this.db.query<{ at: number | null }>(
        "select min(coalesce(lease_until, run_after))::int as at from workflows where status = 'running'",
      );
      const at = next.rows[0]?.at;
      if (at === null || at === undefined) return;
      this.clock = Math.max(this.clock, at);
    }
  }

  async get(id: number) {
    const wf = (await this.db.query<Workflow>("select * from workflows where id = $1", [id])).rows[0];
    if (!wf) return null;
    const journal = (await this.db.query("select step, result, at from journal where wf_id = $1 order by at, step", [id])).rows;
    return { ...wf, journal };
  }

  async list(): Promise<Workflow[]> {
    return (await this.db.query<Workflow>("select * from workflows order by id")).rows;
  }
}
