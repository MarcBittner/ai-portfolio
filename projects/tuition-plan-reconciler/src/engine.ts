import { createHmac, timingSafeEqual } from "node:crypto";
import type { PGlite } from "@electric-sql/pglite";
import type { Space } from "./db.ts";

// Published on purpose: the demo signs its own sample webhooks with it.
export const WEBHOOK_SECRET = "demo-secret-not-private";

export type Installment = { id: string; student: string; label: string; amount_cents: number; due: string };
export type Txn = { ref: string; kind: "payment" | "refund"; installment_id: string; amount_cents: number; fee_cents: number; settled: boolean; day: string };
export type PaymentEvent = { id: string; type: "payment.succeeded" | "payment.refunded"; ref: string; installment: string; amount_cents: number };
export type Status = "due" | "paid" | "refunded";

export const sign = (body: string): string => createHmac("sha256", WEBHOOK_SECRET).update(body).digest("hex");

function signatureOk(body: string, signature: string): boolean {
  const expected = Buffer.from(sign(body));
  const given = Buffer.from(signature);
  return expected.length === given.length && timingSafeEqual(expected, given);
}

export function parseEvent(body: string): PaymentEvent | null {
  let e: any;
  try {
    e = JSON.parse(body);
  } catch {
    return null;
  }
  const text = (v: unknown) => typeof v === "string" && v.length > 0 && v.length <= 60;
  const amount = Number.isInteger(e?.amount_cents) && Math.abs(e.amount_cents) <= 100_000_000;
  if (!amount || ![e.id, e.ref, e.installment].every(text)) return null;
  // The sign of the amount is fixed by the event type, so a payment can never reduce a balance.
  if (e.type === "payment.succeeded" && e.amount_cents > 0) return e;
  if (e.type === "payment.refunded" && e.amount_cents < 0) return e;
  return null;
}

export class Engine {
  db: PGlite;
  s: Space;
  safe: boolean;
  private n = 0;

  constructor(db: PGlite, space: Space, safe = true) {
    this.db = db;
    this.s = space;
    this.safe = safe;
  }

  async log(actor: string, event: string, detail: string): Promise<void> {
    await this.db.query(`insert into ${this.s}.trace (actor, event, detail) values ($1,$2,$3)`, [actor, event, detail]);
  }

  async addInstallment(i: Installment): Promise<void> {
    await this.db.query(`insert into ${this.s}.installments (id, student, label, amount_cents, due) values ($1,$2,$3,$4,$5)`, [i.id, i.student, i.label, i.amount_cents, i.due]);
  }

  /** The simulated payment processor. With an idempotency key a repeated request returns the first charge. */
  async charge(installmentId: string, amount: number, opts: { fee?: number; settled?: boolean } = {}): Promise<PaymentEvent> {
    const key = this.safe ? `charge:${installmentId}` : null;
    const ref = `ch_${String(++this.n).padStart(3, "0")}_${installmentId}`;
    const made = await this.db.query<{ ref: string }>(
      `insert into ${this.s}.processor_txns (ref, idempotency_key, kind, installment_id, amount_cents, fee_cents, settled)
       values ($1,$2,'payment',$3,$4,$5,$6) on conflict (idempotency_key) do nothing returning ref`,
      [ref, key, installmentId, amount, opts.fee ?? 0, opts.settled ?? true],
    );
    const used = made.rows[0]?.ref ?? (await this.db.query<{ ref: string }>(`select ref from ${this.s}.processor_txns where idempotency_key = $1`, [key])).rows[0].ref;
    await this.log("processor", made.rows.length ? "card charged" : "same key: returned the first charge, no new charge", `${used} · ${money(amount)}`);
    return { id: `evt_${used}`, type: "payment.succeeded", ref: used, installment: installmentId, amount_cents: amount };
  }

  async refund(of: PaymentEvent): Promise<PaymentEvent> {
    const ref = `re_${of.ref}`;
    await this.db.query(
      `insert into ${this.s}.processor_txns (ref, kind, installment_id, amount_cents) values ($1,'refund',$2,$3) on conflict (ref) do nothing`,
      [ref, of.installment, -of.amount_cents],
    );
    await this.log("processor", "refund issued", `${ref} · ${money(-of.amount_cents)}`);
    return { id: `evt_${ref}`, type: "payment.refunded", ref, installment: of.installment, amount_cents: -of.amount_cents };
  }

  deliver(e: PaymentEvent): Promise<{ status: number; result: string }> {
    const body = JSON.stringify(e);
    return this.receive(body, sign(body));
  }

  async receive(body: string, signature: string): Promise<{ status: number; result: string }> {
    if (this.safe && !signatureOk(body, signature)) {
      await this.log("webhook", "rejected", "bad signature");
      return { status: 401, result: "bad signature" };
    }
    const e = parseEvent(body);
    if (!e) {
      await this.log("webhook", "rejected", "not a valid payment event");
      return { status: 400, result: "invalid event" };
    }
    const s = this.s;
    const suffix = this.safe ? "" : `#${++this.n}`;
    // Inbox row, ledger entry and school posting commit together or not at all.
    const result = await this.db.transaction(async (tx) => {
      const seen = await tx.query(`insert into ${s}.webhook_inbox values ($1) on conflict do nothing returning 1`, [e.id + suffix]);
      if (seen.rows.length === 0) return "duplicate delivery, ignored";
      const posted = await tx.query(
        `insert into ${s}.ledger (dedupe_key, ref, installment_id, amount_cents) values ($1,$2,$3,$4) on conflict do nothing returning 1`,
        [e.ref + suffix, e.ref, e.installment, e.amount_cents],
      );
      if (posted.rows.length === 0) return "already in the ledger, ignored";
      await tx.query(
        `insert into ${s}.school (dedupe_key, ref, installment_id, amount_cents) values ($1,$2,$3,$4) on conflict do nothing`,
        [e.ref + suffix, e.ref, e.installment, e.amount_cents],
      );
      if (!this.safe) await tx.query(`update ${s}.installments set stored_status = $2 where id = $1`, [e.installment, e.type === "payment.succeeded" ? "paid" : "refunded"]);
      return "posted to ledger and school account";
    });
    await this.log("webhook", result, `${e.type} · ${e.ref}`);
    return { status: 200, result };
  }

  async account(installmentId: string): Promise<{ posted_cents: number; status: Status; charges: number }> {
    const q = async <T>(sql: string) => (await this.db.query<T>(sql, [installmentId])).rows[0];
    const i = await q<{ amount_cents: number; stored_status: Status | null }>(`select amount_cents, stored_status from ${this.s}.installments where id = $1`);
    const l = await q<{ net: number; refunds: number }>(
      `select coalesce(sum(amount_cents),0)::int as net, count(*) filter (where amount_cents < 0)::int as refunds from ${this.s}.ledger where installment_id = $1`,
    );
    const c = await q<{ n: number }>(`select count(*)::int as n from ${this.s}.processor_txns where installment_id = $1 and kind = 'payment'`);
    // With protections on the status is computed from the ledger, so the order events arrive in cannot change it.
    const derived: Status = l.net >= i.amount_cents ? "paid" : l.refunds > 0 ? "refunded" : "due";
    return { posted_cents: l.net, status: this.safe ? derived : (i.stored_status ?? "due"), charges: c.n };
  }

  async trace(): Promise<{ actor: string; event: string; detail: string }[]> {
    return (await this.db.query<any>(`select actor, event, detail from ${this.s}.trace order by seq`)).rows;
  }
}

export function money(cents: number): string {
  return `${cents < 0 ? "-" : ""}$${(Math.abs(cents) / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}
