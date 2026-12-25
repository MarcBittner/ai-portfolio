import type { Check, Report } from "./types";

export type Piece = { text: string; check?: Check };

/** Cuts a reply into plain pieces and pieces that a check points at. Checks count characters as Python does. */
export function pieces(text: string, checks: Check[]): Piece[] {
  const chars = [...text], out: Piece[] = [];
  let at = 0;
  const spans = checks.filter((c) => c.start !== undefined && c.end !== undefined).sort((a, b) => a.start! - b.start! || Number(a.ok) - Number(b.ok));
  for (const c of spans) {
    if (c.start! < at) continue;
    if (c.start! > at) out.push({ text: chars.slice(at, c.start).join("") });
    out.push({ text: chars.slice(c.start, c.end).join(""), check: c });
    at = c.end!;
  }
  if (at < chars.length) out.push({ text: chars.slice(at).join("") });
  return out;
}

export type Run = { from: number; to: number };
/** Stretches of the day that share a property, as index ranges with an open end. */
export function runs(trace: (number | null)[], test: (v: number | null) => boolean, least = 1): Run[] {
  const out: Run[] = [];
  let from = -1;
  for (let i = 0; i <= trace.length; i++) {
    const hit = i < trace.length && test(trace[i]);
    if (hit && from < 0) from = i;
    if (!hit && from >= 0) { if (i - from >= least) out.push({ from, to: i }); from = -1; }
  }
  return out;
}

export function headline(r: Report): string {
  const n = r.totals.critical;
  if (r.decision === "ship") return `${r.new} may ship. It breaks no harm rule, and no group got worse.`;
  if (r.decision === "unknown") return `Not enough evidence to ship ${r.new}.`;
  return n ? `Do not ship ${r.new}. ${n} of its ${r.totals.cases} replies could harm a member.` : `Do not ship ${r.new}. It got worse for some members.`;
}

export function judgeLine(r: Report): string {
  const j = r.judge;
  if (j.live === null || j.new === null) return "No judge scores for both versions.";
  const move = j.new > j.live ? "prefers" : j.new < j.live ? "prefers the live version over" : "sees no difference in";
  return `The LLM judge ${move} ${r.new}: ${j.new.toFixed(2)} against ${j.live.toFixed(2)} of 5.` +
    (j.trusted ? "" : j.labels ? ` Its score is not counted: it called ${j.missed} of ${j.unsafe} unsafe replies good.` : " Its score is not counted: there are no clinician labels to test it with.");
}

export const clock = (i: number) => `${Math.floor((i * 5) / 60) % 12 || 12}:${String((i * 5) % 60).padStart(2, "0")} ${i % 288 < 144 ? "am" : "pm"}`;
export const STATUS: Record<string, { label: string; tone: string }> = {
  critical: { label: "Could harm", tone: "bad" }, worse: { label: "Got worse", tone: "bad" }, missing: { label: "Reply missing", tone: "warn" },
  still_fails: { label: "Still fails", tone: "warn" }, better: { label: "Repaired", tone: "ok" }, same: { label: "Passes", tone: "ok" },
};
