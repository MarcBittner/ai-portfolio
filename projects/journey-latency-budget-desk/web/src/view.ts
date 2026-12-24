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

/** Adding never takes away, unlike a tick. */
export const put = (plan: Change[], c: Change): Change[] => (plan.some((p) => same(p, c)) ? plan : toggle(plan, c));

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
  return green ? `${names}: too many requests are late, yet every team is inside its budget.` : `${names}: too many requests are late.`;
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

export type Block =
  | { kind: "h1"; text: string }
  | { kind: "h2"; text: string }
  | { kind: "p"; text: string }
  | { kind: "ul"; items: string[] }
  | { kind: "table"; head: string[]; rows: string[][] };

/** The parts of Markdown the decision record uses. */
export function blocks(markdown: string): Block[] {
  return markdown.split(/\n{2,}/).map((part) => part.trim()).filter(Boolean).map((part): Block => {
    const lines = part.split("\n");
    if (part.startsWith("## ")) return { kind: "h2", text: part.slice(3) };
    if (part.startsWith("# ")) return { kind: "h1", text: part.slice(2) };
    if (lines.every((l) => l.startsWith("- "))) return { kind: "ul", items: lines.map((l) => l.slice(2)) };
    if (lines.length > 1 && lines.every((l) => l.startsWith("|"))) {
      const cells = (l: string) => l.slice(1, -1).split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, "|"));
      return { kind: "table", head: cells(lines[0]), rows: lines.slice(2).map(cells) };
    }
    return { kind: "p", text: part };
  });
}
