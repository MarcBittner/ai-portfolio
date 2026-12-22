import { parseBrCode } from "./brcode.js";
import { businessById, type Business } from "./business.js";
import { brl, decide, limitFor, salesOn, type Decision } from "./credit.js";
import { project, type FlowDay } from "./cashflow.js";
import { Ledger } from "./ledger.js";

export interface Loan {
  id: string; payee: string; principalCents: number; feeCents: number; dueDay: number; takenDay: number;
  status: "open" | "overdue" | "repaid";
}
export interface Quote { payee: string; city: string; amountCents: number; txid: string; decision: Decision; dueDay: number; flow: FlowDay[] }

export class Conflict extends Error {}

export class Session {
  readonly business: Business;
  day = 0;
  balanceCents: number;
  onTime: number;
  late: number;
  loans: Loan[] = [];
  readonly ledger = new Ledger();
  events: string[] = [];
  private requests = new Map<string, { fingerprint: string; loanId: string }>();
  private webhooks = new Set<string>();

  constructor(businessId: string) {
    this.business = businessById(businessId);
    this.balanceCents = this.business.balanceCents;
    this.onTime = this.business.onTime;
    this.late = this.business.late;
  }

  private log(text: string): void {
    this.events.unshift(`Day ${this.day}: ${text}`);
    this.events.length = Math.min(this.events.length, 30);
  }

  private position() {
    const open = this.loans.filter((l) => l.status !== "repaid");
    return {
      openCents: open.reduce((a, l) => a + l.principalCents + l.feeCents, 0),
      overdue: open.some((l) => l.status === "overdue"),
      onTime: this.onTime, late: this.late, today: this.day,
    };
  }

  quote(code: string, days: number): Quote {
    const charge = parseBrCode(code);
    const decision = decide(this.business, this.position(), charge.amountCents, days);
    return {
      payee: charge.payee, city: charge.city, amountCents: charge.amountCents, txid: charge.txid, decision, dueDay: this.day + days,
      flow: project(this.business, this.day, this.balanceCents, charge.amountCents, decision.totalCents, days),
    };
  }

  pay(code: string, days: number, idempotencyKey: string): { loan: Loan; replayed: boolean } {
    if (!/^[\w-]{8,64}$/.test(idempotencyKey)) throw new Error("idempotency key required");
    const fingerprint = `${code.trim()}|${days}`;
    const seen = this.requests.get(idempotencyKey);
    if (seen) {
      if (seen.fingerprint !== fingerprint) throw new Conflict("this key was already used for a different payment");
      this.log("Second tap ignored: same request key, no second Pix sent");
      return { loan: this.loan(seen.loanId), replayed: true };
    }
    const charge = parseBrCode(code);
    if (this.loans.some((l) => l.id === `F-${charge.txid}`)) throw new Conflict("this bill has already been paid");
    const q = this.quote(code, days);
    if (!q.decision.approved) throw new Conflict("credit not approved for this payment");
    const loan: Loan = {
      id: `F-${charge.txid}`, payee: charge.payee, principalCents: charge.amountCents, feeCents: q.decision.feeCents,
      takenDay: this.day, dueDay: q.dueDay, status: "open",
    };
    this.ledger.post({ ref: `disburse:${loan.id}`, lines: [{ account: "receivable", cents: loan.principalCents }, { account: "settlement", cents: -loan.principalCents }] });
    this.loans.push(loan);
    this.requests.set(idempotencyKey, { fingerprint, loanId: loan.id });
    this.log(`Pix of ${brl(loan.principalCents)} sent to ${loan.payee}; ${brl(loan.principalCents + loan.feeCents)} due on day ${loan.dueDay}`);
    return { loan, replayed: false };
  }

  private loan(id: string): Loan {
    const l = this.loans.find((x) => x.id === id);
    if (!l) throw new Error("unknown payment");
    return l;
  }

  /** The bank's "Pix received" notice. It can arrive more than once; only the first one moves money. */
  repaymentWebhook(endToEndId: string, loanId: string): { applied: boolean } {
    if (this.webhooks.has(endToEndId)) {
      this.log(`Repeat bank notice ${endToEndId} ignored`);
      return { applied: false };
    }
    const loan = this.loan(loanId);
    if (loan.status === "repaid") throw new Conflict("already repaid");
    const total = loan.principalCents + loan.feeCents;
    if (total > this.balanceCents) throw new Conflict(`balance ${brl(this.balanceCents)} is below ${brl(total)}: advance a day to collect more sales`);
    const wasLate = loan.status === "overdue";
    const before = limitFor(this.business, this.onTime, this.late);
    this.ledger.post({
      ref: `repay:${loan.id}`,
      lines: [{ account: "settlement", cents: total }, { account: "receivable", cents: -loan.principalCents }, { account: "fee_income", cents: -loan.feeCents }],
    });
    this.webhooks.add(endToEndId);
    this.balanceCents -= total;
    loan.status = "repaid";
    if (wasLate) this.late++; else this.onTime++;
    this.log(`Repayment of ${brl(total)} received ${wasLate ? "late" : "on time"}; limit ${brl(before)} → ${brl(limitFor(this.business, this.onTime, this.late))}`);
    return { applied: true };
  }

  advance(days: number): void {
    if (!Number.isInteger(days) || days < 1 || days > 14) throw new Error("advance 1 to 14 days");
    if (this.day + days > 120) throw new Error("end of the simulation; reset to start again");
    for (let i = 0; i < days; i++) {
      this.day++;
      const sales = salesOn(this.business, this.day);
      const bills = this.business.obligations.filter((o) => o.day === this.day).reduce((a, o) => a + o.cents, 0);
      this.balanceCents += sales - Math.round(sales * 0.55) - bills;
      for (const l of this.loans) {
        const total = brl(l.principalCents + l.feeCents);
        if (l.status === "open" && l.dueDay - this.day === 2) this.log(`Reminder: ${total} to repay in 2 days`);
        if (l.status === "open" && l.dueDay === this.day) this.log(`Due today: ${total}, Pix code ready in the app`);
        if (l.status === "open" && this.day > l.dueDay) {
          l.status = "overdue";
          this.log(`Overdue: ${total}. New credit paused; offer a renegotiation, no repeat messages today`);
        }
      }
    }
  }

  view() {
    const p = this.position();
    const limitCents = limitFor(this.business, this.onTime, this.late);
    return {
      day: this.day, balanceCents: this.balanceCents, limitCents, openCents: p.openCents,
      availableCents: p.overdue ? 0 : Math.max(0, limitCents - p.openCents),
      onTime: this.onTime, late: this.late, loans: this.loans, events: this.events,
      ledger: {
        entries: this.ledger.entries,
        receivableCents: this.ledger.balance("receivable"),
        settlementCents: this.ledger.balance("settlement"),
        feeIncomeCents: -this.ledger.balance("fee_income") || 0,
      },
    };
  }
}
