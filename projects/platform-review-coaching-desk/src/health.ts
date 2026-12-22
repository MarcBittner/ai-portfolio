import { CHANGES } from "./data.js";
import { findings } from "./review.js";
import type { Theme } from "./standard.js";

export const SIGNALS = [
  { name: "Deploys per week", now: 9, target: 15, higherIsBetter: true },
  { name: "Change failure rate %", now: 18, target: 10, higherIsBetter: false },
  { name: "Minutes to roll back", now: 34, target: 10, higherIsBetter: false },
  { name: "CI run minutes (p50)", now: 21, target: 10, higherIsBetter: false },
  { name: "Checkout availability % (30 d)", now: 99.87, target: 99.95, higherIsBetter: true },
];

/** incidents: how many of the last quarter's incidents share the cause; weeks: rough effort. */
export const INITIATIVES: { name: string; theme: Theme; incidents: number; weeks: number }[] = [
  { name: "Atomic releases with automatic rollback", theme: "safe delivery", incidents: 4, weeks: 3 },
  { name: "Expand-and-contract migration checks in CI", theme: "data safety", incidents: 2, weeks: 2 },
  { name: "OIDC roles instead of static keys", theme: "network and access", incidents: 1, weeks: 2 },
  { name: "SLOs and burn alerts for checkout", theme: "reliability", incidents: 3, weeks: 4 },
];

export function roadmap() {
  const all = CHANGES.flatMap((c) => findings(c));
  return INITIATIVES.map((i) => {
    const hits = all.filter((f) => f.theme === i.theme).length;
    return { ...i, findings: hits, score: Math.round(((i.incidents * 3 + hits) / i.weeks) * 10) / 10 };
  }).sort((a, b) => b.score - a.score);
}
