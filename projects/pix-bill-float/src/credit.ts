import type { Business } from "./business.js";

export const MAX_DAYS = 10;
/** Illustrative flat fee per day, in hundredths of a percent. Synthetic; not any lender's price. */
export const DAILY_FEE_BPS = 30;

export interface Check { rule: string; ok: boolean; detail: string }
export interface Decision {
  approved: boolean; limitCents: number; availableCents: number; feeCents: number; totalCents: number; days: number;
  checks: Check[];
}

export const brl = (cents: number): string =>
  `${cents < 0 ? "-" : ""}R$ ${Math.floor(Math.abs(cents) / 100).toLocaleString("en-US").replace(/,/g, ".")},${String(Math.abs(cents) % 100).padStart(2, "0")}`;

/** Day 0 is a Monday. */
export const salesOn = (b: Business, day: number): number => b.weekCents[day % 7] ?? 0;

export const salesBetween = (b: Business, from: number, days: number): number => {
  let total = 0;
  for (let d = from + 1; d <= from + days; d++) total += salesOn(b, d);
  return total;
};

export const feeFor = (cents: number, days: number): number => Math.ceil((cents * DAILY_FEE_BPS * days) / 10_000);

export function limitFor(b: Business, onTime: number, late: number): number {
  const tenDays = b.weekCents.reduce((a, c) => a + c, 0) * (10 / 7);
  const stability = Math.max(0.4, 1 - b.volatility);
  const history = Math.min(1.5, Math.max(0.3, 0.6 + 0.08 * onTime - 0.2 * late));
  const tenure = b.monthsOnPix >= 6 ? 1 : 0.5;
  return Math.floor((tenDays * 0.45 * stability * history * tenure) / 10_000) * 10_000;
}

export interface Position { openCents: number; overdue: boolean; onTime: number; late: number; today: number }

export function decide(b: Business, p: Position, cents: number, days: number): Decision {
  if (!Number.isInteger(days) || days < 1 || days > MAX_DAYS) throw new Error(`choose 1 to ${MAX_DAYS} days`);
  const limitCents = limitFor(b, p.onTime, p.late);
  const availableCents = Math.max(0, limitCents - p.openCents);
  const feeCents = feeFor(cents, days);
  const totalCents = cents + feeCents;
  const inflow = salesBetween(b, p.today, days);
  const checks: Check[] = [
    { rule: "No overdue amount", ok: !p.overdue, detail: p.overdue ? "a payment is past its due date" : "nothing past due" },
    { rule: "Within available limit", ok: cents <= availableCents, detail: `${brl(cents)} of ${brl(availableCents)} available` },
    {
      rule: "Sales cover repayment",
      ok: totalCents + p.openCents <= Math.floor(inflow * 0.8),
      detail: `${brl(totalCents + p.openCents)} due against ${brl(inflow)} expected Pix sales in ${days} days (80% ceiling)`,
    },
  ];
  return { approved: checks.every((c) => c.ok), limitCents, availableCents, feeCents, totalCents, days, checks };
}
