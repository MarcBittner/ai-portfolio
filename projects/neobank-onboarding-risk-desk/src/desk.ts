import { CURRENCIES, toMinor, toUsdMinor, type Account, type Application, type AuditEntry, type Case, type Currency, type Payment } from "./domain";
import { assess, validateApplication } from "./kyc";
import { HOLD_ABOVE_USD_MINOR, pointsFor, quote, settle, spentTodayUsdMinor, tier } from "./ledger";
import { triage } from "./support";

export class HttpError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

const OPENING_USD = 10000;

export class Desk {
  account: Account | null = null;
  payments: Payment[] = [];
  cases: Case[] = [];
  audit: AuditEntry[] = [];
  private byKey = new Map<string, Payment>();
  private seq = 0;
  constructor(private now: () => number = Date.now) {}

  private id(p: string) {
    return `${p}-${String(++this.seq).padStart(3, "0")}`;
  }
  private log(actor: string, event: string, detail: string) {
    this.audit.push({ at: this.now(), actor, event, detail });
  }

  onboard(body: unknown) {
    const app = validateApplication(body);
    if (typeof app === "string") throw new HttpError(400, app);
    const a = assess(app);
    this.log("kyc-engine", "assessed", `${app.name}: score ${a.score} -> ${a.decision}`);
    if (a.decision === "reject") return { decision: a.decision, assessment: a };
    if (a.decision === "review") {
      const c: Case = { id: this.id("CASE"), kind: "onboarding", subject: app.name, reasons: a.reasons, status: "open", ref: JSON.stringify(app) };
      this.cases.push(c);
      return { decision: a.decision, assessment: a, caseId: c.id };
    }
    return { decision: a.decision, assessment: a, account: this.open(app) };
  }

  private open(app: Application): Account {
    const zero = Object.fromEntries(CURRENCIES.map((c) => [c, 0])) as Record<Currency, number>;
    this.account = { id: this.id("ACC"), holder: app.name, balance: { ...zero, USD: toMinor(OPENING_USD) }, points: 0, dailyLimitUsd: 5000 };
    this.log("system", "account.opened", `${this.account.id} for ${app.name}`);
    return this.account;
  }

  quote(body: any) {
    const { from, to } = this.pair(body);
    const amountMinor = this.amount(body.amount);
    return quote(from, to, amountMinor);
  }

  private pair(body: any) {
    if (!CURRENCIES.includes(body?.from) || !CURRENCIES.includes(body?.to)) throw new HttpError(400, "unknown currency");
    return { from: body.from as Currency, to: body.to as Currency };
  }
  private amount(v: unknown): number {
    const n = Number(v);
    if (!Number.isFinite(n) || n <= 0 || n > 1e6) throw new HttpError(400, "amount must be between 0 and 1,000,000");
    return toMinor(n);
  }

  pay(key: string | undefined, body: any) {
    if (!this.account) throw new HttpError(409, "open an account first");
    if (!key || key.length > 80) throw new HttpError(400, "Idempotency-Key header is required");
    const seen = this.byKey.get(key);
    if (seen) {
      this.log("api", "payment.replayed", `${key} -> ${seen.id}`);
      return { payment: seen, duplicate: true };
    }
    const { from, to } = this.pair(body);
    const amountMinor = this.amount(body.amount);
    const category = ["general", "travel", "fx"].includes(body.category) ? body.category : "general";
    const q = quote(from, to, amountMinor);
    const p: Payment = { id: this.id("PAY"), key, from, to, amountMinor, receivedMinor: q.receivedMinor, rate: q.rate, category, status: "held", points: pointsFor(amountMinor, from, category) };
    if (this.account.balance[from] < amountMinor) {
      this.log("ledger", "payment.rejected", `${p.id} insufficient ${from}`);
      throw new HttpError(422, `Insufficient ${from} balance.`);
    }
    const usd = toUsdMinor(amountMinor, from);
    const today = spentTodayUsdMinor(this.payments);
    if (usd > HOLD_ABOVE_USD_MINOR || today + usd > this.account.dailyLimitUsd * 100) {
      const why = usd > HOLD_ABOVE_USD_MINOR ? "single payment above $2,000" : `would take today's total above the $${this.account.dailyLimitUsd} daily limit`;
      p.note = why;
      this.payments.push(p);
      this.byKey.set(key, p);
      const c: Case = { id: this.id("CASE"), kind: "payment", subject: `${p.id}: ${(amountMinor / 100).toFixed(2)} ${from} -> ${to}`, reasons: [`Held: ${why}.`], status: "open", ref: p.id };
      this.cases.push(c);
      this.log("risk-engine", "payment.held", `${p.id} ${why}`);
      return { payment: p, duplicate: false, caseId: c.id };
    }
    const r = settle(this.account, p);
    if (!r.ok) {
      this.log("ledger", "payment.rejected", `${p.id} ${r.error}`);
      throw new HttpError(r.code, r.error);
    }
    this.payments.push(p);
    this.byKey.set(key, p);
    this.log("ledger", "payment.settled", `${p.id} ${(amountMinor / 100).toFixed(2)} ${from} -> ${(p.receivedMinor / 100).toFixed(2)} ${to}`);
    return { payment: p, duplicate: false };
  }

  decide(caseId: string, approve: boolean) {
    const c = this.cases.find((x) => x.id === caseId);
    if (!c) throw new HttpError(404, "unknown case");
    if (c.status !== "open") throw new HttpError(409, `case already ${c.status}`);
    c.status = approve ? "approved" : "rejected";
    this.log("analyst", `case.${c.status}`, c.id);
    if (c.kind === "onboarding" && approve) this.open(JSON.parse(c.ref));
    if (c.kind === "payment") {
      const p = this.payments.find((x) => x.id === c.ref)!;
      if (approve) {
        const r = settle(this.account!, p);
        if (!r.ok) {
          p.status = "rejected";
          p.note = r.error;
          this.log("ledger", "payment.rejected", `${p.id} ${r.error}`);
        } else this.log("ledger", "payment.settled", `${p.id} after review`);
      } else {
        p.status = "rejected";
        p.note = "declined by analyst";
      }
    }
    return c;
  }

  support(text: unknown) {
    if (typeof text !== "string" || text.trim().length < 3 || text.length > 500) throw new HttpError(400, "message must be 3 to 500 characters");
    const t = triage(text, this.payments, this.cases.some((c) => c.kind === "onboarding" && c.status === "open"));
    this.log("support-bot", `ticket.${t.category}`, t.actions.join("; "));
    return t;
  }

  state() {
    return {
      account: this.account,
      tier: this.account ? tier(this.account.points) : null,
      payments: this.payments,
      cases: this.cases.map(({ ref: _ref, ...c }) => c),
      audit: this.audit,
    };
  }
}
