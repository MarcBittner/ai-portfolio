import type { Choice, Plan, Settings } from "./types";

export const DEFAULTS: Settings = {
  today: "2026-11-16", last_report_end: "2026-01-31", start: "2026-02-01", end: "2027-01-31",
  budget: "14", largest_sample: "25", longest_gap: "90", report_after: "42", days: {},
};

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function day(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  return `${d} ${MONTHS[m - 1]} ${y}`;
}

export function usd(v: number): string {
  if (v >= 999_500) return `$${(v / 1e6).toFixed(2)}m`;
  if (v >= 1000) return `$${Math.round(v / 1000).toLocaleString("en-US")}k`;
  return `$${Math.round(v)}`;
}

export function pct(p: number): string {
  if (p > 0 && p < 0.01) return "under 1%";
  if (p > 0.99 && p < 1) return "over 99%";
  return `${Math.round(p * 100)}%`;
}

export const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

const at = (iso: string) => Date.parse(`${iso}T00:00Z`) / 86_400_000;

/** Which part of the chart a week belongs to. */
export function weekState(first: string, index: number, start: string, end: string, today: string): "out" | "past" | "ahead" {
  const from = at(first) + index * 7;
  if (from + 6 < at(start) || from > at(end)) return "out";
  return from > at(today) ? "ahead" : "past";
}

/** Month names with the week column each one starts in. */
export function monthMarks(first: string, weeks: number): { week: number; name: string }[] {
  const out: { week: number; name: string }[] = [];
  for (let w = 0; w < weeks; w++) {
    const d = new Date((at(first) + w * 7) * 86_400_000);
    const name = MONTHS[d.getUTCMonth()];
    if (out[out.length - 1]?.name !== name) out.push({ week: w, name });
  }
  return out;
}

export const same = (a: Choice, b: Plan) =>
  a.start === b.start && a.end === b.end && [...a.fixes].sort().join() === [...b.fixes].sort().join();

/** Settings as the server wants them, or the sentence that says what is missing. */
export function body(s: Settings): { ok: Record<string, unknown> } | { error: string } {
  const names = {
    budget: ["Engineering days you have", 0, 1000], largest_sample: ["Largest sample", 5, 200],
    longest_gap: ["Longest gap", 0, 365], report_after: ["Days from end to report", 0, 365],
  } as const;
  const out: Record<string, unknown> = {};
  for (const [k, [name, least, most]] of Object.entries(names)) {
    const text = s[k as keyof typeof names].trim();
    const n = Number(text);
    const whole = k !== "budget";
    if (text === "" || !(n >= least && n <= most) || (whole && !Number.isInteger(n)))
      return { error: `${name} must be a ${whole ? "whole " : ""}number from ${least} to ${most.toLocaleString("en-US")}` };
    out[k] = n;
  }
  for (const [k, name] of Object.entries({ today: "Today", last_report_end: "Last report ended", start: "Planned start", end: "Planned end" })) {
    const v = s[k as "today"];
    if (!/^\d{4}-\d\d-\d\d$/.test(v)) return { error: `${name} needs a full date` };
    out[k] = v;
  }
  const days: Record<string, number> = {};
  for (const [k, v] of Object.entries(s.days)) {
    const n = Number(v);
    if (v.trim() === "" || !(n >= 0 && n <= 1000)) return { error: `Engineering days for ${k} must be a number from 0 to 1,000` };
    days[k] = n;
  }
  return { ok: { ...out, days } };
}
