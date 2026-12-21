export type Mode = "ok" | "network_down" | "response_lost" | "device_failed";
export type Status = "captured" | "queued_offline" | "unknown" | "failed";

export interface Ticket { id: string; guest: string; lines: { name: string; cents: number }[] }
export interface Payment {
  id: string; key: string; ticketId: string; cents: number; tipCents: number;
  status: Status; note: string; refundedCents: number; refunds: { key: string; cents: number }[];
}

export const TICKETS: Ticket[] = [
  { id: "T-1001", guest: "Guest A", lines: [{ name: "Root touch-up", cents: 7500 }, { name: "Gloss", cents: 2500 }] },
  { id: "T-1002", guest: "Guest B", lines: [{ name: "Full color + cut", cents: 14500 }, { name: "Shade-matched retail kit", cents: 2900 }] },
];

export const OFFLINE_LIMIT_CENTS = 15000;
export const subtotal = (t: Ticket) => t.lines.reduce((s, l) => s + l.cents, 0);

export class PaymentError extends Error {
  constructor(public status: number, msg: string) { super(msg); }
}

export class Register {
  mode: Mode = "ok";
  payments = new Map<string, Payment>();
  private byKey = new Map<string, Payment>();
  /** The processor's own books: one capture per idempotency key, whatever the register thinks. */
  processor = new Map<string, number>();
  private processorRefunds = new Map<string, number>();
  private seq = 0;

  setMode(m: Mode) {
    if (!["ok", "network_down", "response_lost", "device_failed"].includes(m)) throw new PaymentError(400, "unknown terminal condition");
    this.mode = m;
  }

  private capture(key: string, cents: number) {
    if (!this.processor.has(key)) this.processor.set(key, cents);
  }

  charge(key: string, ticketId: string, tipCents: number): Payment {
    if (!key) throw new PaymentError(400, "idempotency key required");
    const prior = this.byKey.get(key);
    if (prior) return prior;
    const ticket = TICKETS.find((t) => t.id === ticketId);
    if (!ticket) throw new PaymentError(404, "unknown ticket");
    if (!Number.isInteger(tipCents) || tipCents < 0 || tipCents > subtotal(ticket)) throw new PaymentError(400, "tip must be 0 to the ticket amount");
    const cents = subtotal(ticket) + tipCents;
    const p: Payment = { id: `P-${++this.seq}`, key, ticketId, cents, tipCents, status: "failed", note: "", refundedCents: 0, refunds: [] };
    if (this.mode === "device_failed") {
      p.note = "Card reader is not responding. Nothing was charged. Use the backup reader or try again.";
      return p;
    }
    this.register(p, key);
    if (this.mode === "ok") {
      this.capture(key, cents); p.status = "captured"; p.note = "Approved.";
    } else if (this.mode === "response_lost") {
      this.capture(key, cents); p.status = "unknown";
      p.note = "The reader timed out waiting for the answer. The card may have been charged, so do not charge again: check the processor.";
    } else if (cents <= OFFLINE_LIMIT_CENTS) {
      p.status = "queued_offline"; p.note = "Network is down. Approved on the device within the offline limit and queued to send when the network returns.";
    } else {
      this.unregister(p, key);
      p.note = `Network is down and the amount is over the ${OFFLINE_LIMIT_CENTS / 100} offline limit. Nothing was charged.`;
    }
    return p;
  }

  private register(p: Payment, key: string) { this.payments.set(p.id, p); this.byKey.set(key, p); }
  private unregister(p: Payment, key: string) { this.payments.delete(p.id); this.byKey.delete(key); }

  /** Ask the processor what happened to an unknown payment. */
  reconcile(id: string): Payment {
    const p = this.get(id);
    if (p.status !== "unknown") return p;
    if (this.processor.has(p.key)) { p.status = "captured"; p.note = "Processor confirms one capture. Receipt is ready."; }
    else { p.status = "failed"; p.note = "Processor has no charge for this payment. Safe to charge again."; }
    return p;
  }

  restoreNetwork(): Payment[] {
    this.mode = "ok";
    const sent: Payment[] = [];
    for (const p of this.payments.values()) {
      if (p.status !== "queued_offline") continue;
      this.capture(p.key, p.cents); p.status = "captured"; p.note = "Sent after the network returned."; sent.push(p);
    }
    return sent;
  }

  refund(id: string, key: string, cents: number): Payment {
    const p = this.get(id);
    if (!key) throw new PaymentError(400, "idempotency key required");
    if (p.refunds.some((r) => r.key === key)) return p;
    if (p.status !== "captured") throw new PaymentError(409, "only a captured payment can be refunded");
    if (!Number.isInteger(cents) || cents <= 0) throw new PaymentError(400, "refund must be a positive whole number of cents");
    if (p.refundedCents + cents > p.cents) throw new PaymentError(409, "refund is more than what is left on this payment");
    p.refunds.push({ key, cents }); p.refundedCents += cents;
    this.processorRefunds.set(key, cents);
    p.note = p.refundedCents === p.cents ? "Fully refunded." : "Partly refunded.";
    return p;
  }

  receipt(id: string) {
    const p = this.get(id);
    if (p.status !== "captured") throw new PaymentError(409, "no receipt until the payment is captured");
    const t = TICKETS.find((x) => x.id === p.ticketId)!;
    return {
      payment: p.id, ticket: t.id, lines: t.lines, subtotalCents: subtotal(t), tipCents: p.tipCents,
      totalCents: p.cents, refundedCents: p.refundedCents, netCents: p.cents - p.refundedCents,
    };
  }

  get(id: string): Payment {
    const p = this.payments.get(id);
    if (!p) throw new PaymentError(404, "unknown payment");
    return p;
  }

  /** Register view vs processor books. Anything but zero differences is an incident. */
  books() {
    const captured = [...this.payments.values()].filter((p) => p.status === "captured");
    const registerCents = captured.reduce((s, p) => s + p.cents - p.refundedCents, 0);
    const processorCents = [...this.processor.values()].reduce((s, c) => s + c, 0) - [...this.processorRefunds.values()].reduce((s, c) => s + c, 0);
    const pending = [...this.payments.values()].filter((p) => p.status === "unknown" || p.status === "queued_offline").length;
    return { registerCents, processorCents, differenceCents: processorCents - registerCents, pending, captures: this.processor.size };
  }

  state() {
    return { mode: this.mode, tickets: TICKETS.map((t) => ({ ...t, subtotalCents: subtotal(t) })), payments: [...this.payments.values()], books: this.books(), offlineLimitCents: OFFLINE_LIMIT_CENTS };
  }
}
