import type { MinuteStat } from "./sim";

export const SLO_TARGET = 0.995;
export const PAGE_BURN = 14.4;

export function burnRate(stats: MinuteStat[], endInclusive: number, window: number): number {
  const from = Math.max(0, endInclusive - window + 1);
  let total = 0;
  let errors = 0;
  for (let t = from; t <= endInclusive; t++) {
    total += stats[t]?.total ?? 0;
    errors += stats[t]?.errors ?? 0;
  }
  if (!total) return 0;
  return errors / total / (1 - SLO_TARGET);
}

export interface PageAlert {
  firedAt: number;
  shortBurn: number;
  longBurn: number;
}

// Multi-window rule: the long window proves it is sustained, the short one proves it is still happening.
export function firstPage(stats: MinuteStat[], shortWin = 5, longWin = 15): PageAlert | null {
  for (let t = 0; t < stats.length; t++) {
    const s = burnRate(stats, t, shortWin);
    const l = burnRate(stats, t, longWin);
    if (s > PAGE_BURN && l > PAGE_BURN) return { firedAt: t, shortBurn: round(s), longBurn: round(l) };
  }
  return null;
}

function round(n: number): number {
  return Math.round(n * 10) / 10;
}
