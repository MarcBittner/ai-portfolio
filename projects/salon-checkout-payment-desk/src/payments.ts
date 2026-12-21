export type Mode = "approve" | "decline" | "drop_after_approve" | "offline";
export type PayStatus = "captured" | "declined" | "unknown" | "device_offline";

export interface Line { name: string; cents: number }
export interface Payment { id: string; key: string; cents: number; status: PayStatus; ref?: string }
export interface Refund { id: string; key: string; cents: number; ref: string }
export interface Ticket { id: string; lines: Line[]; tipCents: number; payments: Payment[]; refunds: Refund[] }

export class PayError extends Error {
  constructor(public code: number, message: string) { super(message); }
}

const TAX_BP = 875;
export const MANAGER_REFUND_OVER = 20000;

export const subtotal = (t: Ticket) => t.lines.reduce((a, l) => a + l.cents, 0);
export const tax = (t: Ticket) => Math.floor((subtotal(t) * TAX_BP + 5000) / 10000);
export const total = (t: Ticket) => subtotal(t) + tax(t) + t.tipCents;
export const captured = (t: Ticket) => t.payments.filter((p) => p.status === "captured").reduce((a, p) => a + p.cents, 0);
export const refunded = (t: Ticket) => t.refunds.reduce((a, r) => a + r.cents, 0);
export const paid = (t: Ticket) => captured(t) >= total(t);

/** The card processor's own books: the source of truth when a terminal response is lost. */
export class Processor {
  charges = new Map<string, { ref: string; cents: number }>();
  refunds = new Map<string, { ref: string; cents: number }>();
  private n = 0;
  charge(key: string, cents: number) {
    const hit = this.charges.get(key);
    if (hit) return hit;
    const c = { ref: `ch_${++this.n}`, cents };
    this.charges.set(key, c);
    return c;
  }
  refund(key: string, cents: number) {
    const hit = this.refunds.get(key);
    if (hit) return hit;
    const r = { ref: `re_${++this.n}`, cents };
    this.refunds.set(key, r);
    return r;
  }
  lookup(key: string) { return this.charges.get(key); }
  netCents() {
    let a = 0;
    for (const c of this.charges.values()) a += c.cents;
    for (const r of this.refunds.values()) a -= r.cents;
    return a;
  }
}

export class Checkout {
  ticket: Ticket;
  processor = new Processor();
  private seq = 0;
  constructor() {
    this.ticket = {
      id: "T-1042",
      lines: [
        { name: "Root touch-up, permanent color", cents: 7500 },
        { name: "Gloss treatment", cents: 4500 },
        { name: "Color-care shampoo (retail)", cents: 2800 },
      ],
      tipCents: 0, payments: [], refunds: [],
    };
  }

  setTip(cents: number) {
    if (!Number.isInteger(cents) || cents < 0 || cents > subtotal(this.ticket)) throw new PayError(400, "tip must be a whole number of cents, at most the subtotal");
    if (this.ticket.payments.some((p) => p.status === "captured" || p.status === "unknown")) throw new PayError(409, "tip is locked once a payment has been sent");
    this.ticket.tipCents = cents;
  }

  charge(mode: Mode, key: string): Payment {
    const t = this.ticket;
    const prior = t.payments.find((p) => p.key === key);
    if (prior && (prior.status === "captured" || prior.status === "declined")) return prior;
    if (t.payments.some((p) => p.status === "unknown" && p.key !== key)) throw new PayError(409, "an earlier payment has an unknown result: resolve it before taking another");
    if (paid(t)) throw new PayError(409, "ticket is already paid");
    const p: Payment = prior ?? { id: `pay_${++this.seq}`, key, cents: total(t), status: "unknown" };
    if (!prior) t.payments.push(p);
    if (mode === "offline") { p.status = "device_offline"; return p; }
    if (mode === "decline") { p.status = "declined"; return p; }
    const c = this.processor.charge(key, p.cents);
    if (mode === "drop_after_approve") { p.status = "unknown"; return p; }
    p.status = "captured"; p.ref = c.ref;
    return p;
  }

  /** Ask the processor what happened to this key; never charge again. */
  resolve(): Payment {
    const p = this.ticket.payments.find((x) => x.status === "unknown");
    if (!p) throw new PayError(409, "no payment with an unknown result");
    const c = this.processor.lookup(p.key);
    if (c) { p.status = "captured"; p.ref = c.ref; } else p.status = "device_offline";
    return p;
  }

  refund(cents: number, key: string, managerApproved: boolean): Refund {
    const t = this.ticket;
    const prior = t.refunds.find((r) => r.key === key);
    if (prior) {
      if (prior.cents !== cents) throw new PayError(422, "that refund key was used with a different amount");
      return prior;
    }
    if (!Number.isInteger(cents) || cents <= 0) throw new PayError(400, "refund must be a positive whole number of cents");
    const left = captured(t) - refunded(t);
    if (cents > left) throw new PayError(422, `refund exceeds what is left to refund (${left} cents)`);
    if (cents > MANAGER_REFUND_OVER && !managerApproved) throw new PayError(403, "refunds over $200 need a manager");
    const pr = this.processor.refund(key, cents);
    const r: Refund = { id: `ref_${++this.seq}`, key, cents, ref: pr.ref };
    t.refunds.push(r);
    return r;
  }

  /** Our books against the processor's: any difference is a break to investigate. */
  reconcile() {
    const ours = captured(this.ticket) - refunded(this.ticket);
    const theirs = this.processor.netCents();
    const unknown = this.ticket.payments.filter((p) => p.status === "unknown").length;
    return { ours, theirs, balanced: ours === theirs, unknown };
  }

  receipt(): string {
    const t = this.ticket;
    const m = (c: number) => `$${(c / 100).toFixed(2)}`;
    const rows = t.lines.map((l) => `${l.name.padEnd(34)}${m(l.cents).padStart(9)}`);
    rows.push(`${"Tax (8.75%)".padEnd(34)}${m(tax(t)).padStart(9)}`);
    if (t.tipCents) rows.push(`${"Tip".padEnd(34)}${m(t.tipCents).padStart(9)}`);
    rows.push(`${"TOTAL".padEnd(34)}${m(total(t)).padStart(9)}`);
    for (const p of t.payments.filter((x) => x.status === "captured")) rows.push(`Card payment ${p.ref}`.padEnd(34) + m(p.cents).padStart(9));
    for (const r of t.refunds) rows.push(`Refund ${r.ref}`.padEnd(34) + `-${m(r.cents)}`.padStart(9));
    rows.push(`${"Net paid".padEnd(34)}${m(captured(t) - refunded(t)).padStart(9)}`);
    return `SALON CHECKOUT  ticket ${t.id}\n${rows.join("\n")}`;
  }
}
