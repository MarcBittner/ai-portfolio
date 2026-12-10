import type { PGlite } from "@electric-sql/pglite";
import { Crash, Permanent, Transient } from "./errors.ts";

export type FaultKind = "down" | "lost_reply" | "crash" | "decline" | "reject";
export type Fault = { at: "charge" | "issue" | "certificate"; kind: FaultKind };
export type Log = (actor: string, event: string, detail: string) => Promise<void>;

/** Simulated payment processor, policy admin system and certificate mailer. Each honours an idempotency key when given one. */
export class Providers {
  db: PGlite;
  log: Log;
  faults: Fault[] = [];
  chargeCalls = 0;

  constructor(db: PGlite, log: Log) {
    this.db = db;
    this.log = log;
  }

  private take(at: Fault["at"]): FaultKind | undefined {
    const i = this.faults.findIndex((f) => f.at === at);
    if (i < 0) return undefined;
    const kind = this.faults[i].kind;
    // A declined card or a rejected bind stays that way however often it is retried.
    if (kind !== "decline" && kind !== "reject") this.faults.splice(i, 1);
    return kind;
  }

  private async once(table: string, key: string | null, cols: string[], values: unknown[]): Promise<{ id: number; fresh: boolean }> {
    const marks = cols.map((_, i) => `$${i + 2}`).join(",");
    const ins = await this.db.query<{ id: number }>(
      `insert into ${table} (idem_key, ${cols.join(",")}) values ($1, ${marks}) on conflict (idem_key) do nothing returning id`,
      [key, ...values],
    );
    if (ins.rows[0]) return { id: ins.rows[0].id, fresh: true };
    const old = await this.db.query<{ id: number }>(`select id from ${table} where idem_key = $1`, [key]);
    return { id: old.rows[0].id, fresh: false };
  }

  private after(kind: FaultKind | undefined, what: string): void {
    if (kind === "lost_reply") throw new Transient(`timed out waiting for the ${what}`);
    if (kind === "crash") throw new Crash(`worker crashed after the ${what} call`);
  }

  async charge(key: string | null, quoteRef: string, cents: number): Promise<number> {
    this.chargeCalls++;
    const f = this.take("charge");
    if (f === "down") throw new Transient("payment processor returned 503");
    if (f === "decline") {
      await this.log("payments", "declined", `${quoteRef}: card declined`);
      throw new Permanent("card declined");
    }
    const r = await this.once("charges", key, ["quote_ref", "amount_cents"], [quoteRef, cents]);
    await this.log("payments", r.fresh ? "card charged" : "same key: original charge returned", `charge ${r.id} · ${quoteRef}`);
    this.after(f, "payment processor");
    return r.id;
  }

  async refund(chargeId: number): Promise<void> {
    const r = await this.db.query("update charges set status = 'refunded' where id = $1 and status = 'captured' returning id", [chargeId]);
    await this.log("payments", r.rows.length ? "refunded" : "already refunded", `charge ${chargeId}`);
  }

  async issue(key: string | null, quoteRef: string, cents: number): Promise<number> {
    const f = this.take("issue");
    if (f === "down") throw new Transient("policy system returned 503");
    if (f === "reject") throw new Permanent("policy system rejected the bind: class not filed for this state");
    const r = await this.once("policies", key, ["quote_ref", "premium_cents"], [quoteRef, cents]);
    await this.log("policy-admin", r.fresh ? "policy issued" : "same key: original policy returned", `policy ${r.id} · ${quoteRef}`);
    this.after(f, "policy system");
    return r.id;
  }

  async certificate(key: string | null, policyId: number): Promise<number> {
    const f = this.take("certificate");
    if (f === "down") throw new Transient("mailer returned 503");
    const r = await this.once("certificates", key, ["policy_id"], [policyId]);
    await this.log("mailer", r.fresh ? "certificate emailed" : "same key: not sent again", `policy ${policyId}`);
    this.after(f, "mailer");
    return r.id;
  }
}
