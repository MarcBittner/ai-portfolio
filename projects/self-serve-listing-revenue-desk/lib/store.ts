import { JOB_BY_ID, JobId } from "./catalog";
import { NOW, Store, Subscription, TOWNS, seed } from "./data";
import { jobRows, monthlyChurn, mrr, mrrSeries, readout, retention } from "./metrics";

const g = globalThis as unknown as { store?: Store };
export const store = () => (g.store ??= seed());
export const reset = () => {
  g.store = seed();
};

export interface Order {
  business: string;
  town: string;
  job: JobId;
  plan: "monthly" | "one-time";
}

export function parseOrder(body: unknown): Order | string {
  const b = (body ?? {}) as Record<string, unknown>;
  const business = typeof b.business === "string" ? b.business.trim() : "";
  if (!business || business.length > 60) return "Enter a business name (up to 60 characters).";
  if (typeof b.town !== "string" || !TOWNS.includes(b.town)) return "Pick a town.";
  if (typeof b.job !== "string" || !Object.hasOwn(JOB_BY_ID, b.job)) return "Pick the job.";
  const job = b.job as JobId;
  if (b.plan !== "monthly" && b.plan !== "one-time") return "Pick a plan.";
  if (b.plan === "one-time" && JOB_BY_ID[job].recurringNeed) return "One-time pricing is only offered for a one-off job.";
  return { business, town: b.town, job, plan: b.plan };
}

export function placeOrder(order: Order): Subscription {
  const s = store();
  if (s.subs.length > 5000) reset();
  const all = store().subs;
  const sub: Subscription = { id: `S-${1000 + all.length}`, ...order, product: JOB_BY_ID[order.job].product, start: NOW, end: null };
  all.push(sub);
  return sub;
}

/** Newest orders, then the newest orders that have since cancelled. */
const sample = (mine: Subscription[]) => [...mine.slice(-4).reverse(), ...mine.filter((s) => s.end !== null).slice(-4).reverse()];

export function snapshot() {
  const { subs, visitors } = store();
  const jobs = jobRows(subs);
  return {
    totals: {
      mrr: mrr(subs, NOW),
      active: jobs.reduce((t, j) => t + j.active, 0),
      month2: retention(subs, 1),
      churn: monthlyChurn(subs, NOW),
    },
    jobs,
    series: mrrSeries(subs),
    readouts: Object.fromEntries((["all", ...Object.keys(JOB_BY_ID)] as (JobId | "all")[]).map((j) => [j, readout(visitors, j)])),
    recent: Object.fromEntries(Object.keys(JOB_BY_ID).map((j) => [j, sample(subs.filter((s) => s.job === j))])),
  };
}
export type Snapshot = ReturnType<typeof snapshot>;
