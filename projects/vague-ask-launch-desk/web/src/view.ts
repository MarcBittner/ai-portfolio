import type { Desk, PastRow } from "./types";

export type Next = "take_past" | "add_rule" | "launch" | "next_week" | "answer" | "done";

/** The one step that helps most now. The page shows its button and no other in full colour. */
export function nextStep(d: Desk, notARule: boolean): Next {
  if (d.from_past.count) return "take_past";
  if (d.odd.rule && !notARule) return "add_rule";
  if (!d.versions.length) return "launch";
  const waiting = d.questions.some((q) => q.waiting.length);
  if (d.next_week) return d.changed ? "launch" : "next_week";
  if (waiting) return "answer";
  return d.changed ? "launch" : "done";
}

export type Filter = "open" | "rule" | "differ" | "all" | `q:${string}`;

export function filterRows(d: Desk, f: Filter): PastRow[] {
  if (f === "open") return d.rows.filter((r) => r.possible.length > 1);
  if (f === "rule") return d.rows.filter((r) => r.possible.length === 1);
  if (f === "differ") return d.rows.filter((r) => d.odd.rows.includes(r.id));
  if (f.startsWith("q:")) {
    const ids = new Set(d.questions.find((q) => q.id === f.slice(2))?.past);
    return d.rows.filter((r) => ids.has(r.id));
  }
  return d.rows;
}

export const count = (n: number, one: string, many = one + "s") => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
export const money = (n: number) => "$" + n.toLocaleString("en-US", { maximumFractionDigits: 2 });

/** An id for the reader's own request that is not taken yet. */
export function freeId(d: Desk): string {
  let n = 1;
  const taken = new Set([...d.live.map((x) => x.row), ...d.rows].map((r) => r.id.toUpperCase()));
  while (taken.has(`MY-${n}`)) n++;
  return `MY-${n}`;
}
