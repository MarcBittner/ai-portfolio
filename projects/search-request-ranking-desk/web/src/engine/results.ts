import type { Kind } from "./types";

export interface Week { phase: "before" | "after"; branded: number; changed: number; comparison: number }
export interface Shipped { change: string; kind: Kind; forecast: number; weeks: Week[] }
export interface Reading {
  before: number; after: number; total: number; brand: number; market: number; work: number;
  workShare: number; noise: number; ratio: number; verdict: "worked" | "hurt" | "unclear"; expected: number[];
}

const T95 = [0, 12.71, 4.3, 3.18, 2.78, 2.57, 2.45, 2.36, 2.31, 2.26, 2.23, 2.2, 2.18];
const sum = (ws: Week[], k: "branded" | "changed" | "comparison") => ws.reduce((a, w) => a + w[k], 0);

/**
 * Compares the changed pages with similar pages nobody touched. All numbers are visits per 28 days.
 * total = brand + market + work, exactly.
 */
export function readResult(s: Shipped): Reading {
  const b = s.weeks.filter((w) => w.phase === "before"), a = s.weeks.filter((w) => w.phase === "after");
  if (b.length < 4 || a.length < 4) throw new Error(`"${s.change}" needs 4 full weeks before and 4 full weeks after, it has ${b.length} and ${a.length}`);
  if (s.weeks.some((w) => w.comparison <= 0)) throw new Error(`"${s.change}" has a week with no visits on the comparison pages`);
  if (!(s.forecast > 0)) throw new Error(`"${s.change}" has no forecast to compare with`);
  const kb = 4 / b.length, ka = 4 / a.length;
  const Cb = sum(b, "comparison") * kb, Ca = sum(a, "comparison") * ka;
  const rb = sum(b, "changed") / sum(b, "comparison"), ra = sum(a, "changed") / sum(a, "comparison");
  const brand = sum(a, "branded") * ka - sum(b, "branded") * kb, market = rb * (Ca - Cb), work = (ra - rb) * Ca;
  const ratios = b.map((w) => w.changed / w.comparison), mean = ratios.reduce((x, y) => x + y, 0) / ratios.length;
  const sd = Math.sqrt(ratios.reduce((x, r) => x + (r - mean) ** 2, 0) / (ratios.length - 1));
  const noise = (T95[b.length - 1] ?? 2.1) * sd * Math.sqrt(1 / b.length + 1 / a.length) * Ca;
  return {
    before: (sum(b, "branded") + sum(b, "changed")) * kb, after: (sum(a, "branded") + sum(a, "changed")) * ka,
    total: brand + market + work, brand, market, work, workShare: rb ? (ra - rb) / rb : 0, noise,
    ratio: Math.max(0, work / s.forecast), verdict: Math.abs(work) <= noise ? "unclear" : work > 0 ? "worked" : "hurt",
    expected: s.weeks.map((w) => w.comparison * rb),
  };
}
