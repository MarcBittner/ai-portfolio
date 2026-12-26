import type { Log } from "./model";

/** Chance of at most k misses in n cases at miss rate p. */
function atMost(k: number, n: number, p: number) {
  let term = Math.exp(n * Math.log1p(-p)), sum = term;
  for (let i = 1; i <= k; i++) {
    term *= ((n - i + 1) / i) * (p / (1 - p));
    sum += term;
  }
  return sum;
}

/** Highest miss rate that still fits the cases seen, with 95% confidence (exact binomial). */
export function missBound(misses: number, cases: number): number {
  if (misses >= cases) return 1;
  let low = 0, high = 1;
  for (let i = 0; i < 60; i++) {
    const mid = (low + high) / 2;
    if (atMost(misses, cases, mid) > 0.05) low = mid;
    else high = mid;
  }
  return high;
}

/** Cases needed before this number of misses fits under the limit. */
export function needed(misses: number, limit: number): number {
  let high = Math.max(8, misses + 1);
  while (missBound(misses, high) > limit) high *= 2;
  let low = Math.floor(high / 2);
  while (high - low > 1) {
    const mid = Math.floor((low + high) / 2);
    if (missBound(misses, mid) > limit) low = mid;
    else high = mid;
  }
  return high;
}

export interface Evidence { rule: string; alerts: number; minutes: number; cases: number; misses: number; bound: number; allowed: boolean; needs: number; critical: number }

/** For each rule: how often the agent called an alert harmless that an analyst found to be real. */
export function evidence(log: Log, limit: number): Evidence[] {
  const rules = new Map<string, Evidence>();
  for (const a of log.alerts) {
    let e = rules.get(a.rule);
    if (!e) rules.set(a.rule, (e = { rule: a.rule, alerts: 0, minutes: 0, cases: 0, misses: 0, bound: 1, allowed: false, needs: 0, critical: 0 }));
    e.alerts++;
    e.minutes += a.minutes;
    if (a.severity === "critical") e.critical++;
    if (a.agent === "harmless" && a.severity !== "critical") {
      e.cases++;
      if (a.real) e.misses++;
    }
  }
  return [...rules.values()].map((e) => {
    const bound = missBound(e.misses, e.cases);
    return { ...e, bound, allowed: bound <= limit, needs: needed(e.misses, limit) };
  }).sort((a, b) => b.minutes - a.minutes);
}
