import { JOBS, JobId, ONE_TIME_PRICE, PRODUCTS } from "./catalog";
import { NOW, MONTHS, Subscription, Visitor } from "./data";

export const activeIn = (s: Subscription, m: number) => s.plan === "monthly" && s.start <= m && (s.end === null || s.end > m);

export const mrr = (subs: Subscription[], m: number) => subs.reduce((t, s) => t + (activeIn(s, m) ? PRODUCTS[s.product].monthly : 0), 0);

export const oneTimeRevenue = (subs: Subscription[], m: number) => subs.filter((s) => s.plan === "one-time" && s.start === m).length * ONE_TIME_PRICE;

/** Share of monthly buyers still paying `after` months later, over cohorts old enough to know. */
export function retention(subs: Subscription[], after: number): number | null {
  const eligible = subs.filter((s) => s.plan === "monthly" && s.start + after <= NOW);
  if (!eligible.length) return null;
  return eligible.filter((s) => activeIn(s, s.start + after)).length / eligible.length;
}

export function monthlyChurn(subs: Subscription[], m: number): number {
  const before = subs.filter((s) => activeIn(s, m - 1));
  return before.length ? before.filter((s) => !activeIn(s, m)).length / before.length : 0;
}

export function jobRows(subs: Subscription[]) {
  return JOBS.map((j) => {
    const mine = subs.filter((s) => s.job === j.id);
    return {
      job: j.id,
      active: mine.filter((s) => activeIn(s, NOW)).length,
      mrr: mrr(mine, NOW),
      oneTime: oneTimeRevenue(mine, NOW),
      month2: retention(mine, 1),
      month4: retention(mine, 3),
    };
  });
}

export const mrrSeries = (subs: Subscription[]) => MONTHS.map((month, i) => ({ month, mrr: mrr(subs, i) }));

export interface Readout {
  visitors: number;
  control: { n: number; conversion: number; perVisitor: number };
  variant: { n: number; conversion: number; perVisitor: number };
  lift: number;
  low: number;
  high: number;
  verdict: "Ship it" | "Stop" | "Not proven yet";
  provenRevenue: number;
}

function arm(vs: Visitor[]) {
  const n = vs.length;
  const mean = n ? vs.reduce((t, v) => t + v.revenue, 0) / n : 0;
  const variance = n > 1 ? vs.reduce((t, v) => t + (v.revenue - mean) ** 2, 0) / (n - 1) : 0;
  return { n, mean, variance, conversion: n ? vs.filter((v) => v.revenue > 0).length / n : 0 };
}

/** 90-day revenue per checkout visitor, difference of means with a 95% normal interval. */
export function readout(visitors: Visitor[], job: JobId | "all"): Readout {
  const vs = job === "all" ? visitors : visitors.filter((v) => v.job === job);
  const a = arm(vs.filter((v) => v.arm === "control"));
  const b = arm(vs.filter((v) => v.arm === "job-first"));
  const lift = b.mean - a.mean;
  const se = Math.sqrt(a.variance / Math.max(a.n, 1) + b.variance / Math.max(b.n, 1));
  const low = lift - 1.96 * se;
  const high = lift + 1.96 * se;
  return {
    visitors: vs.length,
    control: { n: a.n, conversion: a.conversion, perVisitor: a.mean },
    variant: { n: b.n, conversion: b.conversion, perVisitor: b.mean },
    lift,
    low,
    high,
    verdict: low > 0 ? "Ship it" : high < 0 ? "Stop" : "Not proven yet",
    provenRevenue: low > 0 ? Math.round(lift * b.n) : 0,
  };
}
