import type { Case, Check, Opened, Review, Rulings, Spec, Tally } from "./types";

export type Version = { spec: Spec; rulings: Rulings };
export type Work = Version & { name: string; recorded: string; submitted: Check[]; past: Version[] };

export const start = (o: Opened, name: string): Work =>
  ({ name, spec: o.spec, recorded: o.recorded, submitted: o.spec.checks, rulings: {}, past: [] });

export const change = (w: Work, next: Partial<Version>): Work =>
  // A second quick click changes nothing, so it must not become a step that Undo has to pass.
  JSON.stringify([w.spec, w.rulings]) === JSON.stringify([next.spec ?? w.spec, next.rulings ?? w.rulings]) ? w
    : { ...w, ...next, past: [...w.past, { spec: w.spec, rulings: w.rulings }].slice(-30) };

export const undo = (w: Work): Work => {
  const last = w.past.at(-1);
  return last ? { ...w, ...last, past: w.past.slice(0, -1) } : w;
};

const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export function headline(r: Review): string {
  const wrong = (r.verdicts.wrong_pass ?? 0) + (r.verdicts.wrong_fail ?? 0);
  if (r.findings.some((f) => f.kind === "reference" || f.kind === "broken" || f.kind === "stale")) return `${r.findings[0].title}.`;
  if (r.reversal) return `The grader ranks ${r.reversal.grader} first. The evidence says ${r.reversal.checked} is better.`;
  if (wrong) return `${wrong} of ${plural(r.solve.runs, "reward")} ${wrong === 1 ? "is" : "are"} wrong.`;
  if (r.verdicts.open) return `${plural(r.verdicts.open, "run")} need${r.verdicts.open === 1 ? "s" : ""} your ruling.`;
  if (r.findings.length) return `${r.findings[0].title}.`;
  return "Every reward matches the evidence. This task can be listed.";
}

export function summary(r: Review): string {
  const v = r.verdicts;
  const parts = [
    v.right && `${v.right} scored right`,
    v.wrong_pass && `${v.wrong_pass} paid for wrong work`,
    v.wrong_fail && `${v.wrong_fail} refused for correct work`,
    v.open && `${v.open} waiting for your ruling`,
    v.void && `${v.void} not counted because the environment failed`,
  ].filter(Boolean);
  return `${plural(r.solve.runs, "recorded run")}: ${parts.join(", ")}.`;
}

const pct = (n: number, of: number) => (of ? `${Math.round((100 * n) / of)}%` : "none");

export const paid = (t: Tally) => ({ rate: pct(t.reported, t.runs), count: `${t.reported} of ${t.runs}` });

export function solved(t: Tally) {
  const range = t.low !== t.high;
  return {
    rate: range ? `${pct(t.low, t.valid).replace("%", "")} to ${pct(t.high, t.valid)}` : pct(t.low, t.valid),
    count: `${range ? `${t.low} to ${t.high}` : t.low} of ${t.valid}`,
  };
}

export type Mark = { text: string; tone: "ok" | "bad" | "ask" | "off" };

export function mark(c: Case): Mark {
  if (c.id === "probe:idle" && c.reward > 0) return { text: "Paid for nothing", tone: "bad" };
  switch (c.verdict) {
    case "right": return { text: c.passed ? "Rightly paid" : "Rightly refused", tone: "ok" };
    case "wrong_pass": return { text: "Paid for wrong work", tone: "bad" };
    case "wrong_fail": return { text: "Refused correct work", tone: "bad" };
    case "open": return { text: "Needs your ruling", tone: "ask" };
    case "void": return { text: "Not counted", tone: "off" };
  }
}

/** Probes that behave are folded away; the two everybody asks about always show. */
export const quiet = (c: Case) =>
  c.kind === "probe" && mark(c).tone === "ok" && c.id !== "probe:reference" && c.id !== "probe:idle";

export const canRule = (c: Case) => c.id !== "probe:reference" && c.id !== "probe:idle" && c.verdict !== "void";

export const money = (n: number) => n.toFixed(2);

export const cell = (v: unknown) => (v === null || v === undefined ? "none" : String(v));

export const sameChecks = (a: Check[], b: Check[]) => JSON.stringify(a) === JSON.stringify(b);

/** Work saved by an older version of the page must not break this one. */
export function readSaved(text: string | null): Record<string, Work> {
  try {
    const all = JSON.parse(text ?? "{}") as Record<string, Work>;
    return Object.fromEntries(Object.entries(all).filter(([, w]) =>
      Array.isArray(w?.spec?.checks) && Array.isArray(w.submitted) && Array.isArray(w.past) && typeof w.rulings === "object"
      && typeof w.recorded === "string"));
  } catch {
    return {};
  }
}
