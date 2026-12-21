export const SLO_TARGET = 0.9999;
export const MONTH_SEC = 30 * 24 * 3600;

export interface Incident {
  name: string;
  minutes: number;
  /** fraction of requests failing during the incident, 0..1 */
  severity: number;
}

export interface BudgetReport {
  target: number;
  budgetSec: number;
  burnedSec: number;
  remainingSec: number;
  remainingPct: number;
  availability: number;
  verdict: "ok" | "at-risk" | "exhausted";
  rows: { name: string; burnedSec: number; pctOfBudget: number }[];
}

export const budgetSeconds = (target = SLO_TARGET) => Math.round(MONTH_SEC * (1 - target) * 10) / 10;

export function budgetReport(incidents: Incident[], target = SLO_TARGET): BudgetReport {
  const budgetSec = budgetSeconds(target);
  const rows = incidents.map((i) => {
    const burnedSec = Math.round(i.minutes * 60 * i.severity * 10) / 10;
    return { name: i.name, burnedSec, pctOfBudget: Math.round((burnedSec / budgetSec) * 1000) / 10 };
  });
  const burnedSec = Math.round(rows.reduce((a, r) => a + r.burnedSec, 0) * 10) / 10;
  const remainingSec = Math.round((budgetSec - burnedSec) * 10) / 10;
  const remainingPct = Math.round((remainingSec / budgetSec) * 1000) / 10;
  return {
    target,
    budgetSec,
    burnedSec,
    remainingSec,
    remainingPct,
    availability: Math.round((1 - burnedSec / MONTH_SEC) * 1e7) / 1e7,
    verdict: remainingSec < 0 ? "exhausted" : remainingPct < 25 ? "at-risk" : "ok",
    rows,
  };
}

/** Burn rate: how many times faster than "exactly on budget" the budget is being spent. */
export function burnRate(errorRatio: number, target = SLO_TARGET) {
  return Math.round((errorRatio / (1 - target)) * 10) / 10;
}

/** Multi-window alert rule: page when both the 1h and 5m windows burn above 14.4x (2% of a 30d budget in an hour). */
export function pageNow(err5m: number, err1h: number, target = SLO_TARGET) {
  return burnRate(err5m, target) >= 14.4 && burnRate(err1h, target) >= 14.4;
}
