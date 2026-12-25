import type { Action, Comparison, Review, Settled } from "./api";

export const day = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-US", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
export const shortDay = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-US", { day: "numeric", month: "short", timeZone: "UTC" });
export const percent = (part: number) => `${Math.round(part * 100)}%`;
export const times = (r: number | null) => (r === null ? "none due" : `${r.toFixed(2)}×`);
export const money = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;
export const whole = (n: number) => Math.round(n).toLocaleString("en-US");

export const ACTION: Record<Action, string> = {
  hold: "Leave it running", recalibrate: "Correct the level only", retrain: "Retrain, corrected for late filing",
  wait: "Wait, do not touch it",
};

export function headline(r: Review): string {
  const v = r.verdict;
  if (v.action === "retrain") return v.segments.length ? `Retrain. The problem is ${v.segments.join(" and ")}` : "Retrain. The ranking has changed";
  if (v.action === "wait") return v.until ? `Wait until ${day(v.until)}` : "Too few cases to judge. Review more weeks";
  return ACTION[v.action];
}

/** What a plain monitor concludes: outcomes seen so far over outcomes predicted, with no thought for late ones. */
export function plainSays(p: { ratio: number; alarm: boolean }): string {
  if (!p.alarm) return "No alarm";
  return p.ratio < 1 ? "Alarm: predicts too many" : "Alarm: predicts too few";
}

/** Why the plain ratio misleads, in this model's own numbers. */
export function whyNotPlain(r: Review, outcomes: string): string {
  const o = r.overall;
  if (r.finished_only) return "";
  const due = `Only about ${whole(o.expected_now)} of the ${whole(o.expected_total)} predicted ${outcomes} were due by today, and ${whole(o.seen)} have come in.`;
  const low = o.ratio !== null && o.ratio < 1 / (1 + r.tolerance);
  if (r.plain.alarm && r.plain.ratio < 1 && low) return `Part of that gap is ${outcomes} that are not in yet, but not all of it. ${due}`;
  if (r.plain.alarm && r.plain.ratio < 1) return `The plain alarm says "predicts too many" because it counts ${outcomes} that are not in yet. ${due}`;
  if (!r.plain.alarm && (r.verdict.action === "retrain" || r.verdict.action === "recalibrate")) return `The plain monitor is quiet because late ${outcomes} hide the problem. ${due}`;
  return due;
}

export type Words = { name: string; cases: string; outcomes: string };

/** The note for the person who owns the business result. Only numbers that are on the page. */
export function note(w: Words, r: Review, c: Comparison | null, s: Settled | null): string {
  const o = r.overall;
  const out = [
    `${w.name}, ${day(r.as_of)}. Decision: ${headline(r)}.`,
    `In the ${w.cases} from ${day(r.window_start)} to ${day(r.window_end)} we predicted ${whole(o.expected_total)} ${w.outcomes} and have seen ${whole(o.seen)}.`,
  ];
  if (!r.finished_only) {
    out.push(`The two cannot be compared yet: ${w.outcomes} can take up to ${r.filing_window} days to come in, and only about ${whole(o.expected_now)} were due by today.`);
  }
  out.push(r.verdict.why);
  const pick = c?.pick && c.rows.find((x) => x.id === c.pick);
  if (pick) out.push(`Of the ${c!.rows.length} options tested, the choice is: ${pick.name}. ${c!.note}`);
  else if (c) out.push(c.note);
  const settled = pick && s?.rows.find((x) => x.id === pick.id);
  if (settled) out.push(`Settled later, on ${day(s!.final_on)}, with the ${w.cases} from ${day(s!.start)} to ${day(s!.end)}: predicted ${whole(settled.predicted)}, happened ${whole(s!.actual)}, cost ${money(settled.cost)}.`);
  return out.join("\n");
}
