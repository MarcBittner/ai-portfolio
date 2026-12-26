import type { Kind, Plan, Row, Status } from "./types";

const DAY = 86_400_000;
const utc = (iso: string) => new Date(`${iso}T00:00:00Z`);
const FMT = new Intl.DateTimeFormat("en-US", { weekday: "short", month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });

export const showDate = (iso: string | null) => (iso ? FMT.format(utc(iso)) : "No date");

export function daysLeft(iso: string | null, today: string): string {
  if (!iso) return "";
  const n = Math.round((utc(iso).getTime() - utc(today).getTime()) / DAY);
  if (n === 0) return "today";
  if (n < 0) return `${-n} day${n === -1 ? "" : "s"} ago`;
  return `in ${n} day${n === 1 ? "" : "s"}`;
}

export const KIND: Record<Kind, string> = {
  order: "Set by the court", rule: "Counted by rule", service: "Counted from service", agreed: "Agreed by counsel",
};

const GROUPS: [string, string, Status[]][] = [
  ["Waits for your answer", "waits", ["waits"]],
  ["Moves", "moves", ["moves", "off", "new"]],
  ["Does not move", "stays", ["stays"]],
  ["Done", "done", ["done"]],
];

export function groups(rows: Row[]) {
  const at = (r: Row) => r.after ?? r.before ?? "9999";
  return GROUPS.map(([title, tone, statuses]) => ({
    title, tone,
    rows: rows.filter((r) => statuses.includes(r.status)).sort((a, b) => at(a).localeCompare(at(b))),
  })).filter((g) => g.rows.length > 0);
}

/** The two things to know first: how much moves, and what is still due soon although the order just came in. */
export function summary(plan: Plan, today: string): string {
  const n = (s: Status[]) => plan.rows.filter((r) => s.includes(r.status)).length;
  const soon = plan.rows.filter((r) => r.status === "stays" && r.after && r.after >= today && utc(r.after).getTime() - utc(today).getTime() <= 14 * DAY);
  const waits = n(["waits"]);
  return `${n(["moves", "off", "new"])} change, ${n(["stays"])} do not${waits ? `, ${waits} wait for your answer` : ""}.`
    + (soon.length ? ` Still due within 14 days: ${soon.map((r) => `${r.name} (${showDate(r.after)})`).join(", ")}.` : "");
}

export interface Piece { text: string; tone: string; active: boolean }

/** Cuts the order into marked and plain pieces. A sentence that waits for an answer wins over one that moves a date. */
export function pieces(text: string, plan: Plan, active: [number, number] | null): Piece[] {
  const marks = [
    ...plan.holds.map((h) => ({ start: h.start, end: h.end, tone: h.answer ? "moves" : "waits" })),
    ...plan.rows.filter((r) => r.start !== null).map((r) => ({ start: r.start!, end: r.end!, tone: "moves" })),
  ];
  const cuts = [...new Set([0, text.length, ...marks.flatMap((m) => [m.start, m.end]), ...(active ?? [])])].sort((a, b) => a - b);
  return cuts.slice(0, -1).map((a, i) => {
    const b = cuts[i + 1];
    return {
      text: text.slice(a, b),
      tone: marks.find((m) => m.start <= a && m.end >= b)?.tone ?? "",
      active: !!active && active[0] <= a && active[1] >= b,
    };
  });
}

export function approveLabel(plan: Plan): string {
  const open = plan.holds.filter((h) => !h.answer).length;
  if (open) return `Answer ${open} question${open === 1 ? "" : "s"} first`;
  if (!plan.changes) return "Nothing to change";
  return `Put ${plan.changes} change${plan.changes === 1 ? "" : "s"} on the calendar`;
}
