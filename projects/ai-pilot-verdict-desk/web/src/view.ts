import type { Decision, Quality, Result, Slot, Verdict } from "./types";

export const whole = (n: number) => Math.round(n).toLocaleString("en-US");
export const money = (n: number) => `${n < 0 ? "-" : ""}$${whole(Math.abs(n))}`;
export const mins = (n: number | null) => (n === null ? "no fair comparison" : `${n.toFixed(1)} min`);
export const rate = (wrong: number, reads: number) => (reads ? `${((100 * wrong) / reads).toFixed(1)}%` : "no reads");
export const ICON: Record<Verdict, string> = { go: "✓", fix: "!", test: "?", redo: "↻", stop: "✕" };
export const READING: Record<Quality["status"], string> = { within: "Within your limit", worse: "Worse with AI", unsure: "Too few reads" };

export type Bar = { label: string; value: number | null; lost: string };

/** Each row takes out one thing that is not the tool. Rows that change nothing are said to change nothing. */
export function peel(r: Result): Bar[] {
  const t = r.time;
  const step = (before: number | null, after: number | null, what: string, back: string) => {
    if (before === null || after === null) return "";
    const d = before - after;
    if (Math.abs(d) < 0.05) return "Changes nothing here.";
    return d > 0 ? `${d.toFixed(1)} min was ${what}.` : `${(-d).toFixed(1)} min was hidden by ${back}.`;
  };
  return [
    { label: "As reported", value: t.reported, lost: "Average with AI against average without." },
    { label: "Rework counted", value: t.with_rework, lost: step(t.reported, t.with_rework, "work moved to later fixes", "rework on the usual cases") },
    { label: "Same kind of case", value: t.same_kind, lost: step(t.with_rework, t.same_kind, "easier cases going to AI", "harder cases going to AI") },
    { label: "Same reviewer too", value: t.fair,
      lost: t.fair === null ? "Too few reviewers worked both ways." : step(t.same_kind, t.fair, "faster reviewers using AI", "slower reviewers using AI") },
  ];
}

export function scale(values: number[]): (v: number) => number {
  const lo = Math.min(0, ...values), hi = Math.max(0.1, ...values);
  return (v) => (100 * (v - lo)) / (hi - lo);
}

/** What the last edit did, in words. Empty when no answer moved. */
export function moved(before: Decision | null, after: Decision): string[] {
  if (!before) return [];
  const out: string[] = [];
  for (const r of after.pilots) {
    const old = before.pilots.find((p) => p.name === r.name);
    if (old && old.verdict !== r.verdict) out.push(`${r.name}: ${old.label} → ${r.label}. ${r.why.join(" ")}`);
  }
  const queue = (d: Decision) => d.reads.map((x) => x.pilot).join(", then ") || "nobody";
  if (queue(before) !== queue(after)) out.push(`Second reads now go to ${queue(after)}.`);
  if (before.head.backed_hours !== after.head.backed_hours)
    out.push(`Hours the logs back: ${whole(before.head.backed_hours)} → ${whole(after.head.backed_hours)} a year.`);
  return out;
}

/** Spreadsheets run cells that start with these signs, and reviewer names come from the visitor's own file. */
const cell = (s: string) => `"${(/^[=+\-@\t]/.test(s) ? "'" : "") + s.replace(/"/g, '""')}"`;

export function sheetCsv(sheet: Slot[]): string {
  const rows = sheet.flatMap((s) => s.order.map((arm, i) => [cell(s.reviewer), cell(s.case_type), i + 1, arm].join(",")));
  return ["reviewer,case_type,next_case,arm", ...rows].join("\n");
}
