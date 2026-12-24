import type { Capability } from "./types";

const Z = 1.645; // one-sided 95%
export const CALLS_PER_DAY = 40;

/** The lowest true pass rate the test conversations still allow. */
export function wilsonLower(passed: number, total: number): number {
  if (total <= 0) return 0;
  const p = passed / total;
  const z2 = Z * Z;
  return (p + z2 / (2 * total) - Z * Math.sqrt((p * (1 - p)) / total + z2 / (4 * total * total))) / (1 + z2 / total);
}

export interface Gap {
  state: "proven" | "unproven" | "below";
  lower: number;
  moreCalls: number;
  days: number;
}

export function languageGap(e: NonNullable<Capability["evidence"]>, tuneDays: number): Gap {
  const bar = e.bar / 100;
  const lower = wilsonLower(e.passed, e.total);
  const rate = e.total ? e.passed / e.total : 0;
  if (e.total && lower >= bar) return { state: "proven", lower, moreCalls: 0, days: 0 };
  if (rate <= bar) return { state: "below", lower, moreCalls: 0, days: tuneDays };
  let lo = e.total;
  let hi = 10_000_000;
  while (hi - lo > 1) {
    const mid = Math.floor((lo + hi) / 2);
    if (wilsonLower(rate * mid, mid) >= bar) hi = mid;
    else lo = mid;
  }
  const moreCalls = hi - e.total;
  return { state: "unproven", lower, moreCalls, days: Math.min(tuneDays, Math.ceil(moreCalls / CALLS_PER_DAY)) };
}

export const isReady = (c: Capability) => (c.evidence ? languageGap(c.evidence, c.ownDays ?? 1).state === "proven" : c.ready);

export const daysToClose = (c: Capability): number | null =>
  c.ownDays === null ? null : c.evidence ? languageGap(c.evidence, c.ownDays).days : c.ownDays;
