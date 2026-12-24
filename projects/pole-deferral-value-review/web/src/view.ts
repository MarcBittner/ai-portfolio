import type { Load, Row } from "./types";

export const money = (n: number) => (n < 0 ? "-" : "") + "$" + Math.abs(Math.round(n)).toLocaleString("en-US");
export const count = (n: number) => n.toLocaleString("en-US");
export const many = (n: number, one: string) => `${count(n)} ${one}${Math.abs(n) === 1 ? "" : "s"}`;
export const signed = (n: number) => (n > 0 ? "+" : "") + money(n);
export const percent = (x: number) => `${+(x * 100).toFixed(2)} %`;

export const DECISION: Record<Row["decision"], string> = { keep: "Keep", replace: "Replace", measure: "Measure first" };

/** What is wrong with a typed number, or nothing. Limits of a percentage are shares, as the server keeps them. */
export function numberProblem(text: string, [low, high]: [number, number], { percent = false, whole = false, optional = false } = {}): string {
  const by = percent ? 100 : 1, n = Number(text);
  if (text.trim() === "" && optional) return "";
  if (text.trim() === "" || !Number.isFinite(n) || n < low * by || n > high * by || (whole && !Number.isInteger(n)))
    return `Enter a ${whole ? "whole " : ""}number from ${low * by} to ${count(high * by)}.`;
  return "";
}

/** Wind load grows with the square of the speed. The steady loads do not change. */
export function atWind(loads: Load[], ruleMph: number, mph: number) {
  const share = (mph / ruleMph) ** 2;
  return loads.map((l) => ({ ...l, wind_lb: l.wind_lb * share, moment: l.wind_moment * share + l.steady_moment }));
}

export function factorAt(loads: Load[], strength: number, ruleMph: number, mph: number): number {
  return strength / atWind(loads, ruleMph, mph).reduce((sum, l) => sum + l.moment, 0);
}

export function status(r: Row): string {
  if (r.decision === "replace") return r.state === "done" ? "Weak, order done" : "Weak, replace";
  if (r.decision === "measure") return "Not settled";
  if (!r.proven) return "Passes on assumed values only";
  if (r.booked) return "Booked";
  if (r.used) return "Order stopped, period open";
  if (r.spent_anyway) return "Spent anyway";
  if (r.still_open) return "Order still open";
  if (!r.order_id) return "No order found";
  return "Order changed before the result";
}

export function problemRows(rows: { row: number }[], total: number): string {
  return total > rows.length ? `First ${rows.length} of ${count(total)} places` : `${many(total, "place")}`;
}
