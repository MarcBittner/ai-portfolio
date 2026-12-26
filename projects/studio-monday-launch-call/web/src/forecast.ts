import type { Part } from "./types.ts";

/** Further away than this, at the pace of the last tests, counts as stuck. */
export const FAR = 6;

export interface Forecast {
  /** Null when the part does not get there. */
  rounds: number | null;
  stuck: boolean;
  why: "met" | "pace" | "far" | "flat" | "worse" | "estimate" | "yours";
  /** Share of the failures that is still there after each round. */
  keep: number | null;
  /** Rounds to the bar at this pace, even when that is too far. */
  distance: number | null;
}

/**
 * Failures shrink by a steady share from round to round. The share comes from the last two steps only:
 * early rounds fix the easy failures and would promise too much.
 */
export function forecast(part: Part, planned: number, expected?: number): Forecast {
  const last = part.rounds.at(-1);
  const steps = Math.min(2, part.rounds.length - 1);
  const failing = (i: number) => 1 - part.rounds[i].passed / part.rounds[i].cases;
  const allowed = 1 - part.bar / 100;
  const met = !!last && last.passed / last.cases >= part.bar / 100 - 1e-9;
  if (expected !== undefined && !met) return { rounds: expected, stuck: false, why: "yours", keep: null, distance: null };
  if (met) return { rounds: 0, stuck: false, why: "met", keep: null, distance: 0 };
  if (steps < 1) return { rounds: planned, stuck: false, why: "estimate", keep: null, distance: null };
  const now = failing(part.rounds.length - 1);
  const before = failing(part.rounds.length - 1 - steps);
  const keep = before > 0 ? (now / before) ** (1 / steps) : Infinity;
  if (keep >= 1) return { rounds: null, stuck: true, why: keep > 1 ? "worse" : "flat", keep, distance: null };
  const distance = Math.ceil(Math.log(allowed / now) / Math.log(keep) - 1e-9);
  if (distance > FAR) return { rounds: null, stuck: true, why: keep > 0.9 ? "flat" : "far", keep, distance };
  return { rounds: distance, stuck: false, why: "pace", keep, distance };
}

/** The lowest true pass rate, in percent, that this result still fits (Wilson, one-sided 95%). */
export function lowest(passed: number, cases: number): number {
  const z2 = 1.644854 ** 2;
  const p = passed / cases;
  const root = Math.sqrt(z2 * ((p * (1 - p)) / cases + z2 / (4 * cases * cases)));
  return (100 * (p + z2 / (2 * cases) - root)) / (1 + z2 / cases);
}
