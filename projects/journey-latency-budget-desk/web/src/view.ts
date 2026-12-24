import type { Analysis, Change, Row } from "./types";

export const seconds = (ms: number) => `${parseFloat((ms / 1000).toFixed(2))} s`;

/** One setting per kind, step and journey: a new value replaces the old one. */
export const keyOf = (c: Change) => [c.kind, c.step, c.kind === "timeout" ? c.journey ?? "" : ""].join("|");

export const same = (a: Change, b: Change) =>
  keyOf(a) === keyOf(b) && valueOf(a) === valueOf(b);

const valueOf = (c: Change) =>
  c.kind === "timeout" ? c.ms : c.kind === "attempts" ? c.max : c.kind === "model" ? c.model : "";

export function toggle(plan: Change[], c: Change): Change[] {
  if (plan.some((p) => same(p, c))) return plan.filter((p) => !same(p, c));
  return [...plan.filter((p) => keyOf(p) !== keyOf(c)), c];
}

/** Only what the server reads, so labels never travel back. */
export function bare(c: Change): Change {
  switch (c.kind) {
    case "timeout": return { kind: c.kind, step: c.step, ms: c.ms, journey: c.journey };
    case "attempts": return { kind: c.kind, step: c.step, max: c.max };
    case "model": return { kind: c.kind, step: c.step, model: c.model };
    default: return { kind: c.kind, step: c.step };
  }
}

export function headline(a: Analysis): string {
  const broken = a.today.filter((j) => !j.ok);
  if (!broken.length) return "Every journey keeps its promise today.";
  const late = broken.filter((j) => j.time === "misses").map((j) => j.name);
  if (!late.length) return `${broken.map((j) => j.name).join(" and ")}: a promise is not proven.`;
  const budgets = a.steps.filter((s) => s.budget_ms !== null);
  const green = budgets.length > 0 && budgets.every((s) => s.inside_budget);
  const names = late.join(" and ");
  return green ? `${names}: too many late, and every team is inside its budget.` : `${names}: too many late.`;
}

export function bars(row: Row, axis: number) {
  const pct = (ms: number) => Math.min(100, Math.max(0, (100 * ms) / axis));
  return {
    whole: { left: pct(row.start), width: pct(row.end) - pct(row.start) },
    waited: row.waited.map(([a, b]) => ({ left: pct(a), width: pct(b) - pct(a) })),
  };
}

export function axisEnd(...ends: number[]): number {
  const top = Math.max(...ends, 1);
  const unit = 10 ** Math.floor(Math.log10(top));
  return ([1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((m) => m * unit >= top) ?? 10) * unit;
}
