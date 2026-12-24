import type { Group, Link, Review } from "./api";

export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const dollars = (n: number) => `${n < 0 ? "-" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`;
export const percent = (part: number, whole: number) => (whole ? Math.round((100 * part) / whole) : 0);

export const STATE: Record<string, string> = {
  stalled: "Stalled", slipping: "Slipping", unsafe: "Unsafe use", growing: "Growing", working: "At goal", early: "Too few weeks",
};

export const TABS = ["Monday review", "Quarter plan", "Return", "Your files"] as const;
export type Tab = (typeof TABS)[number];
export const toHash = (t: Tab) => `#${t.toLowerCase().replace(" ", "-")}`;
export const fromHash = (hash: string): Tab => TABS.find((t) => toHash(t) === hash) ?? TABS[0];

/** The first thing to do in a group, for a screen too narrow to show all six links in a row. */
export function first(g: Pick<Group, "first_break" | "steps" | "links">): string {
  const link = g.links.find((l) => l.key === g.first_break);
  return link ? `Fix first: ${link.label.toLowerCase()}` : g.steps[0]?.title ?? "";
}

/** The word in one cell of the chain. Only a group that needs action has a first break to act on. */
export function cell(link: Link, group: Pick<Group, "first_break" | "steps">): { text: string; kind: string } {
  if (link.status === "broken") {
    if (link.key === group.first_break) return { text: "Fix first", kind: "first" };
    return group.steps.some((s) => s.link === link.key) ? { text: "Then", kind: "later" } : { text: "Weak", kind: "weak" };
  }
  if (link.status === "assumed") return { text: "Assumed", kind: "assumed" };
  return link.status === "ok" ? { text: "Holds", kind: "ok" } : { text: "Can't tell", kind: "unknown" };
}

export function headline(h: Review["headline"]): { title: string; sub: string } {
  const title = h.action === 0
    ? `No fix is open in the ${plural(h.groups, "group")} shown.`
    : `AI use needs a fix in ${h.action} of ${h.groups} groups. Training is the right first step in ${h.training || "none"}.`;
  const sub = h.booked === 0 ? "No workshops are booked."
    : h.hold === 0 ? `${plural(h.booked, "workshop")} booked, and every one goes where skill is what is missing.`
    : `${plural(h.booked, "workshop")} booked. Hold ${h.hold} and get back ${plural(h.hold_hours, "hour")} and `
      + `${plural(h.hold_days, "travel day")}.`;
  return { title, sub };
}

export function change(g: Pick<Group, "habit" | "habit_before">): string {
  if (g.habit_before === null) return "";
  const d = g.habit - g.habit_before;
  return d === 0 ? "no change" : `${d > 0 ? "+" : "−"}${Math.abs(d)} in four weeks`;
}

export function readNumber(text: string, low: number, high: number, whole: boolean): number | null {
  const n = Number(text);
  if (text.trim() === "" || !Number.isFinite(n) || n < low || n > high || (whole && !Number.isInteger(n))) return null;
  return n;
}
