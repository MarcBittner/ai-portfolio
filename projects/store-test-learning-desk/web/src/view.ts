import type { Counts, Evidence, Row, Rules, Store } from "./types";

export const pct = (x: number, digits = 1): string => {
  const s = (x * 100).toFixed(digits);
  return Number(s) === 0 ? `${(0).toFixed(digits)}%` : `${x > 0 ? "+" : "−"}${s.replace("-", "")}%`;
};

/** A change in percentage points, already times 100. */
export const points = (x: number): string => pct(x / 100, 2).replace("%", "");

export const money = (x: number): string => {
  const r = Math.abs(x) >= 1000 ? Math.round(x / 100) * 100 : Math.round(x);
  return `${r < 0 ? "−" : ""}$${Math.abs(r).toLocaleString("en-US")}`;
};

export const whole = (x: number): string => Math.round(x).toLocaleString("en-US");

/** Position of a value on a bar that runs from lo to hi, kept inside the bar. */
export const place = (x: number, lo: number, hi: number): number => Math.min(100, Math.max(0, ((x - lo) / (hi - lo)) * 100));

export const span = (values: number[]): [number, number] => {
  const lo = Math.min(-0.02, ...values), hi = Math.max(0.02, ...values);
  const pad = (hi - lo) * 0.04;
  return [lo - pad, hi + pad];
};

export const REASON: Record<string, string> = {
  case_study: "Case study. Only winners get written up, so the losers are missing.",
  split: "Broken split. Traffic was meant to be shared evenly and was not.",
  few_orders: "Under 30 orders in one version. Too few to read.",
  private: "This store does not share its results.",
  stopped_early: "Stopped early. Its own uplift can read high, so it is never quoted alone.",
};

export const RULES: { key: keyof Rules; name: string; why: string }[] = [
  { key: "split", name: "Leave out tests with a broken split", why: "If counts per version differ more than chance allows, some visitors went missing." },
  { key: "case_studies", name: "Leave out case studies", why: "Nobody writes up the tests that lost." },
  { key: "few_orders", name: "Leave out tests under 30 orders", why: "The uplift of a tiny test is mostly noise." },
  { key: "sharing", name: "Keep private stores private", why: "A store that said no teaches only itself." },
];

type State = "next" | "untested" | "poor" | "ship" | "rerun" | "drop";
export const STATE: Record<State, string> = {
  next: "Test next", untested: "Not tested here", poor: "Not worth a test", ship: "Tested here: keep it",
  rerun: "Tested here: undecided", drop: "Tested here: drop it",
};
export const state = (r: Row, first: Row | undefined): State =>
  r.status !== "test" ? r.status : r.net <= 0 ? "poor" : r === first ? "next" : "untested";

export type Preset = "flat" | "win" | "broken";

/** A plausible 4-week result at this store, to fill the form with. */
export const preset = (kind: Preset, s: Store, exposure: number): Counts => {
  const side = Math.max(1, Math.round((s.monthly_visitors / 30) * 28 * exposure / 2));
  const a = Math.round(side * s.conversion);
  const b = Math.min(side, Math.round(a * (kind === "win" ? 1.09 : 1)));
  return {
    planned_visitors: side * 2, visitors_a: side, orders_a: a,
    visitors_b: kind === "broken" ? Math.max(b, Math.round(side * 0.9)) : side, orders_b: b,
  };
};

export const leftOut = (es: Evidence[]): Evidence[] => es.filter((e) => !e.used);
