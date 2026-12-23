import type { Difference } from "./types";

export const money = (cents: number) =>
  (cents < 0 ? "-$" : "$") + Math.round(Math.abs(cents) / 100).toLocaleString("en-US");

export const percent = (part: number, whole: number) => (whole ? `${((100 * part) / whole).toFixed(1)}%` : "n/a");

const points = (v: number) => `${v > 0 ? "+" : ""}${(100 * v).toFixed(1)}`;

export const interval = (d: Difference) => `${points(d.value)} points (95% range ${points(d.low)} to ${points(d.high)})`;
