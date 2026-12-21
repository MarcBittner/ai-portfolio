import { FX_SPREAD, USD_RATE, toUsdMinor, type Account, type Currency, type Payment } from "./domain";

export function quote(from: Currency, to: Currency, amountMinor: number) {
  const mid = USD_RATE[to] / USD_RATE[from];
  const rate = mid * (1 - (from === to ? 0 : FX_SPREAD));
  return { mid, rate, receivedMinor: Math.floor(amountMinor * rate) };
}

export const HOLD_ABOVE_USD_MINOR = 200000;

export function pointsFor(amountMinor: number, from: Currency, category: Payment["category"]): number {
  const usd = toUsdMinor(amountMinor, from) / 100;
  const mult = category === "travel" ? 3 : category === "fx" ? 2 : 1;
  return Math.floor(usd / 10) * mult;
}

export function tier(points: number): "Bronze" | "Silver" | "Gold" {
  return points >= 2000 ? "Gold" : points >= 500 ? "Silver" : "Bronze";
}

export function spentTodayUsdMinor(payments: Payment[]): number {
  return payments.filter((p) => p.status === "settled").reduce((s, p) => s + toUsdMinor(p.amountMinor, p.from), 0);
}

export type PayResult = { ok: true; payment: Payment } | { ok: false; code: 422; error: string };

export function settle(acct: Account, p: Payment): PayResult {
  if (acct.balance[p.from] < p.amountMinor) {
    return { ok: false, code: 422, error: `Insufficient ${p.from} balance.` };
  }
  acct.balance[p.from] -= p.amountMinor;
  acct.balance[p.to] += p.receivedMinor;
  acct.points += p.points;
  p.status = "settled";
  return { ok: true, payment: p };
}
