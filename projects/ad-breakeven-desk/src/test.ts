import { economics, type Offer } from "./offer.ts";
import type { Ad, Angle } from "./write.ts";

export const DAILY_SPEND = 120;
const CPC = 1.1;

export interface Result { id: string; spend: number; clicks: number; orders: number; days: number }
export type Call = "Scale" | "Stop" | "Keep testing";
export interface Verdict { call: Call; cpa: number | null; low: number; high: number | null; profit: number; why: string }

// Hidden true click-to-order rates of the simulator. The desk never reads them when deciding.
const TRUE_RATE: Record<Angle, number> = { routine: 0.022, ingredient: 0.028, offer: 0.052, guarantee: 0.043, taste: 0.014 };

function random(seed: string) {
  let h = 2166136261;
  for (const c of seed) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  return () => {
    h = Math.imul(h ^ (h >>> 15), 2246822507);
    h = Math.imul(h ^ (h >>> 13), 3266489909);
    return ((h ^= h >>> 16) >>> 0) / 4294967296;
  };
}

export function runDay(ad: Ad, prior: Result | undefined): Result {
  const r = prior ?? { id: ad.id, spend: 0, clicks: 0, orders: 0, days: 0 };
  const next = random(`${ad.angle}|${ad.headline}|${r.days}`);
  const clicks = Math.round((DAILY_SPEND / CPC) * (0.85 + next() * 0.3));
  let orders = 0;
  for (let i = 0; i < clicks; i++) if (next() < TRUE_RATE[ad.angle]) orders++;
  return { id: ad.id, spend: r.spend + DAILY_SPEND, clicks: r.clicks + clicks, orders: r.orders + orders, days: r.days + 1 };
}

export function wilson(orders: number, clicks: number, z = 1.64): [number, number] {
  if (clicks <= 0) return [0, 1];
  const p = orders / clicks;
  const d = 1 + (z * z) / clicks;
  const mid = (p + (z * z) / (2 * clicks)) / d;
  const half = (z * Math.sqrt((p * (1 - p)) / clicks + (z * z) / (4 * clicks * clicks))) / d;
  return [Math.max(0, mid - half), Math.min(1, mid + half)];
}

export function judge(r: Result, offer: Offer): Verdict {
  const { breakevenCpa } = economics(offer);
  const [lowRate, highRate] = wilson(r.orders, r.clicks);
  const cost = r.clicks ? r.spend / r.clicks : 0;
  const low = highRate ? cost / highRate : 0;
  const high = lowRate > 0 ? cost / lowRate : null;
  const cpa = r.orders ? r.spend / r.orders : null;
  const profit = Math.round(r.orders * breakevenCpa - r.spend);
  const money = (n: number) => `$${n.toFixed(2)}`;
  if (breakevenCpa <= 0 || low > breakevenCpa)
    return { call: "Stop", cpa, low, high, profit, why: `Even a good run costs ${money(low)} per order, above the ${money(breakevenCpa)} breakeven.` };
  if (high !== null && high < breakevenCpa)
    return { call: "Scale", cpa, low, high, profit, why: `Even a bad run costs ${money(high)} per order, under the ${money(breakevenCpa)} breakeven.` };
  return { call: "Keep testing", cpa, low, high, profit, why: `${r.orders} orders is not enough: the true cost could be either side of ${money(breakevenCpa)}.` };
}
