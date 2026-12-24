import type { Call, Review, Rule, Verdict, Week } from "./api";

export const VERDICT: Record<Verdict, string> = {
  ready: "Ready for the AE", callback: "Call back first", later: "Too early", release: "Cancel", stop: "Do not contact",
};

/** Adds a question and the buyer's answer to the end of the call. Line breaks would start a new speaker. */
export function withAnswer(call: Call, question: string, answer: string, rep: string, buyer: string): Call {
  const flat = (s: string) => s.replace(/\s+/g, " ").trim();
  return { ...call, transcript: `${call.transcript.trimEnd()}\n${rep}: ${flat(question)}\n${buyer}: ${flat(answer)}` };
}

export function headline(w: Week): string {
  const gap = w.target - w.ready;
  if (gap <= 0) return `${w.ready} of ${w.booked} would be accepted. That meets your target of ${w.target}.`;
  const saved = Math.min(gap, w.savable);
  const left = gap - saved;
  const rest = !w.savable ? `Book ${gap} more to reach ${w.target}.`
    : left ? `Save ${saved} with a call-back and book ${left} more to reach ${w.target}.`
      : `Save ${saved} with a call-back and you reach your target of ${w.target}.`;
  return `${w.booked} booked, but ${w.ready} would be accepted. ${rest}`;
}

const cell = (v: string) => {
  const safe = /^[=+\-@\t]/.test(v) ? `'${v}` : v; // a spreadsheet would run it as a formula
  return /[",\n]/.test(safe) ? `"${safe.replace(/"/g, '""')}"` : safe;
};

export function crmCsv(reviews: Review[]): string {
  if (!reviews.length) return "";
  const cols = Object.keys(reviews[0].crm);
  return [cols, ...reviews.map((r) => cols.map((c) => r.crm[c] ?? ""))].map((row) => row.map(cell).join(",")).join("\r\n") + "\r\n";
}

const KEY = "booked-meeting-check-v1";
export interface Saved { calls: Call[]; rule: Rule; selected: string }

export function load(store: Pick<Storage, "getItem">): Saved | null {
  try {
    const s = JSON.parse(store.getItem(KEY) ?? "null");
    return Array.isArray(s?.calls) && s.calls.length && s.rule ? s : null;
  } catch { return null; }
}
export function save(store: Pick<Storage, "setItem">, s: Saved) {
  try { store.setItem(KEY, JSON.stringify(s)); } catch { /* private mode or full: the page still works until it is closed */ }
}
