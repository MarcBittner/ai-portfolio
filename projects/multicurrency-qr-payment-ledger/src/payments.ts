import { Ledger, LedgerError, type Currency } from "./ledger";
import { quote, type Quote } from "./fx";

export type Status = "authorized" | "settled" | "failed";
export interface Payment { id: string; user: string; merchant: string; quote: Quote; status: Status; seq: number }
export interface WebhookEvent { eventId: string; paymentId: string; seq: number; type: "authorized" | "settled" | "failed" }
export interface Log { at: number; text: string }

export class Engine {
  ledger = new Ledger();
  payments = new Map<string, Payment>();
  seenEvents = new Set<string>();
  parked = new Map<string, WebhookEvent[]>();
  log: Log[] = [];
  private n = 0;

  constructor() {
    this.ledger.post("seed:topup", "wallet top-up", [
      { account: "bank:cash", currency: "USD", amount: 50000 },
      { account: "wallet:ana", currency: "USD", amount: -50000 },
    ]);
  }

  private note(text: string) {
    this.log.push({ at: ++this.n, text });
  }

  pay(idemKey: string, user: string, merchant: string, to: Exclude<Currency, "USD">, localMinor: number): { payment: Payment; replayed: boolean } {
    const id = `pay_${idemKey}`;
    const existing = this.payments.get(id);
    if (existing) {
      if (existing.quote.localMinor !== localMinor || existing.merchant !== merchant) throw new LedgerError(`idempotency key ${idemKey} reused with a different body`);
      this.note(`retry of ${idemKey} returned the original payment; nothing posted twice`);
      return { payment: existing, replayed: true };
    }
    const q = quote(to, localMinor);
    const bal = -(this.ledger.balances()[`wallet:${user}:USD`] ?? 0);
    if (bal < q.usdMinor) throw new LedgerError(`insufficient balance: need ${q.usdMinor}, have ${bal}`);
    this.ledger.post(`hold:${id}`, `FX locked ${q.rate.toFixed(4)} ${to}/USD, hold funds`, [
      { account: `wallet:${user}`, currency: "USD", amount: q.usdMinor },
      { account: "fx:clearing", currency: "USD", amount: -q.usdMinor },
    ]);
    const p: Payment = { id, user, merchant, quote: q, status: "authorized", seq: 1 };
    this.payments.set(id, p);
    this.note(`${id}: hold ${q.usdMinor} USD-cents, rate locked at ${q.rate.toFixed(4)}`);
    return { payment: p, replayed: false };
  }

  webhook(ev: WebhookEvent): string {
    if (this.seenEvents.has(ev.eventId)) {
      this.note(`webhook ${ev.eventId} is a duplicate: ignored`);
      return "duplicate";
    }
    const p = this.payments.get(ev.paymentId);
    if (!p) throw new LedgerError(`unknown payment ${ev.paymentId}`);
    this.seenEvents.add(ev.eventId);
    if (ev.seq !== p.seq + 1) {
      const q = this.parked.get(p.id) ?? [];
      q.push(ev);
      this.parked.set(p.id, q);
      this.note(`webhook ${ev.eventId} (seq ${ev.seq}) arrived early, expected ${p.seq + 1}: parked`);
      return "parked";
    }
    this.apply(p, ev);
    for (;;) {
      const q = this.parked.get(p.id) ?? [];
      const nxt = q.find((e) => e.seq === p.seq + 1);
      if (!nxt) break;
      this.parked.set(p.id, q.filter((e) => e !== nxt));
      this.apply(p, nxt);
    }
    return "applied";
  }

  private apply(p: Payment, ev: WebhookEvent) {
    p.seq = ev.seq;
    if (ev.type === "settled") {
      const { to, localMinor, usdMinor } = p.quote;
      this.ledger.post(`settle:${p.id}`, `settled to ${p.merchant}`, [
        { account: "fx:clearing", currency: "USD", amount: usdMinor },
        { account: "fx:position", currency: "USD", amount: -usdMinor },
        { account: "fx:position", currency: to, amount: localMinor },
        { account: `payable:${p.merchant}`, currency: to, amount: -localMinor },
      ]);
      p.status = "settled";
    } else if (ev.type === "failed") {
      this.ledger.post(`release:${p.id}`, "provider failed, hold released", [
        { account: "fx:clearing", currency: "USD", amount: p.quote.usdMinor },
        { account: `wallet:${p.user}`, currency: "USD", amount: -p.quote.usdMinor },
      ]);
      p.status = "failed";
    }
    this.note(`${p.id}: event ${ev.eventId} (${ev.type}, seq ${ev.seq}) applied -> ${p.status}`);
  }
}
