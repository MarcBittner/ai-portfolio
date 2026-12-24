import type { Result } from "./types";

export function span(sec: number): string {
  const n = Math.round(Math.abs(sec));
  const sign = sec < 0 && n > 0 ? "-" : "";
  return n < 60 ? `${sign}${n}s` : `${sign}${Math.floor(n / 60)}m ${String(n % 60).padStart(2, "0")}s`;
}

/** Build time if the causes at the ticked positions had not happened. */
export function predicted(r: Result, fixed: Set<number>): number {
  let mask = r.subsets.length - 1;
  for (const i of fixed) mask &= ~(1 << i);
  const saved = r.subsets[r.subsets.length - 1] - r.subsets[mask];
  return (r.slow.observed || r.replayAll) - saved;
}

/** Time the ticked fixes save together, and the sum of what each would save alone. */
export function together(r: Result, fixed: Set<number>): { saved: number; apart: number } {
  const now = predicted(r, new Set());
  return { saved: now - predicted(r, fixed), apart: [...fixed].reduce((n, i) => n + r.factors[i].alone, 0) };
}

/** What an upload that stopped part way looks like. */
export const cutOff = (log: string) => log.slice(0, Math.floor(log.length * 0.7));
