export type Frequency = "annual" | "quarterly" | "monthly" | "weekly" | "daily" | "many";
export type Risk = "normal" | "higher";

export interface Settings {
  sizes: Record<Frequency, [normal: number, higher: number]>;
  /** Share of the whole list that could be wrong and still be tolerated. */
  tolerable: number;
  confidence: number;
  /** A fixed control must run at least this many days before it is retested. */
  minDays: number;
}

export const FREQUENCIES: { id: Frequency; label: string; upTo: number }[] = [
  { id: "annual", label: "Once a year", upTo: 1 },
  { id: "quarterly", label: "Quarterly", upTo: 4 },
  { id: "monthly", label: "Monthly", upTo: 12 },
  { id: "weekly", label: "Weekly", upTo: 52 },
  { id: "daily", label: "Daily", upTo: 365 },
  { id: "many", label: "Many times a day", upTo: Infinity },
];

export const DEFAULT_SETTINGS: Settings = {
  sizes: { annual: [1, 1], quarterly: [2, 2], monthly: [2, 5], weekly: [5, 15], daily: [20, 40], many: [25, 60] },
  tolerable: 0.1, confidence: 0.9, minDays: 30,
};

export const annualised = (count: number, days: number) => Math.round((count * 365) / days);
export const frequencyOf = (perYear: number): Frequency => FREQUENCIES.find((f) => perYear <= f.upTo)!.id;
export const frequencyLabel = (f: Frequency) => FREQUENCIES.find((x) => x.id === f)!.label.toLowerCase();
export const requiredSize = (f: Frequency, risk: Risk, s: Settings) => s.sizes[f][risk === "higher" ? 1 : 0];

/** Chance of finding at most x bad items when n of N are tested and `bad` are really wrong (hypergeometric). */
function atMost(N: number, bad: number, n: number, x: number): number {
  const lnC = (a: number, b: number) => {
    let s = 0;
    for (let i = 1; i <= b; i++) s += Math.log((a - b + i) / i);
    return s;
  };
  let p = 0;
  for (let k = Math.max(0, n - (N - bad)); k <= Math.min(x, bad, n); k++) p += Math.exp(lnC(bad, k) + lnC(N - bad, n - k) - lnC(N, n));
  return p;
}

/**
 * Smallest sample in which x exceptions still show, at the wanted confidence, that no more than the
 * tolerable share of the whole list is wrong. Null when even testing everything could not show it.
 */
export function expansionSize(N: number, x: number, tolerable: number, confidence: number): number | null {
  const tooMany = Math.floor(tolerable * N + 1e-9) + 1;
  if (x >= tooMany) return null;
  let lo = 1, hi = N;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (atMost(N, tooMany, mid, x) <= 1 - confidence + 1e-12) hi = mid; else lo = mid + 1;
  }
  return lo;
}
