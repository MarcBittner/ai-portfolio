export type Fact = { name: string; by: "agent" | "caller"; question: string; says: string[]; unless: string[] };
export type Found = { value: boolean | null; line: number | null; quote: string; note: string };
export type Read = { by: "phrases" | "model"; facts: Record<string, Found> };
export type Draft = { label: string; facts: Fact[]; reads: Record<string, Read> };
export type Feature = { name: string; rule: string };
export type State = { live: Draft | null; draft: Draft | null; on: string[]; features: Feature[]; calls_day: number; call_tokens: number };
export type Line = { who: "agent" | "caller"; text: string };
export type Answer = boolean | null;
export type Score = { answers: Record<string, Answer>; right: number; wrong: number[]; unsure: number[]; never?: number[] };
export type Row = { id: string; name: string; rule: string; feature: boolean; shared: Score; own: Score | null; was?: number; lost: number[]; verdict: "ready" | "blocked" | "outside" | "keeps" | "breaks"; why: string };
export type Judged = { rows: Row[]; broken: string[]; joins: string[]; after: string[]; bill: number; reads: Record<string, Read>; by_model: number; label: string; facts: Fact[] };
export type Team = { id: string; name: string; word: string; asks: string; rule: string; yes: string; no: string; feature?: boolean; live?: boolean; own: Score | null };
export type BillLine = { id: string; name: string; prompt: number; price_in: number; out: number; price_out: number; day: number };
export type Desk = {
  calls: { id: number; title: string; lines: Line[]; truth: Record<string, boolean> }[]; teams: Team[]; apart: number[]; meaning: number[];
  draft: Judged | null; live: Judged | null; bill: { today: number; live: number | null; lines: BillLine[] }; versions: Record<string, Draft>; model: boolean;
};

export const FRESH: State = { live: null, draft: null, on: [], features: [], calls_day: 18000, call_tokens: 1900 };

export const LABELS: Record<string, string> = {
  agreed_time: "time agreed", fee_paid: "fee paid", price_given: "price given", cancelled: "cancelled",
  callback_wanted: "call back asked", no_contact: "contact refused", emergency: "emergency",
};
export const label = (fact: string) => LABELS[fact] ?? fact;
export const dollars = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;
export const inWords = (rule: string) => rule.replace(/[a-z]+(?:_[a-z]+)+/g, (w) => label(w));
export const list = (names: string[]) => (names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`);
export const sayAnswer = (a: Answer | undefined) => (a === true ? "Yes" : a === false ? "No" : "Unsure");

export function restore(text: string | null): State {
  try {
    const got = JSON.parse(text ?? "");
    if (!got || typeof got !== "object" || !Array.isArray(got.on) || !Array.isArray(got.features)) return FRESH;
    return { ...FRESH, ...got };
  } catch {
    return FRESH;
  }
}

/** One phrase a line. */
export const phrases = (typed: string) => [...new Set(typed.split("\n").map((p) => p.trim()).filter(Boolean))];

export type Step = { text: string; go?: "read" | "release" | "second" | "third" | "feature" };
/** The one next step. Every step is also a button further down the page. */
export function nextStep(d: Desk, on: string[]): Step {
  const names = (ids: string[]) => list(d.teams.filter((t) => ids.includes(t.id)).map((t) => t.name));
  if (d.draft) {
    if (d.draft.broken.length) return d.draft.label !== d.versions[2].label
      ? { text: "This version is held. Change its wording below, or drop it." }
      : { text: `Next: narrow the wording, so ${list(d.draft.broken)} stay${d.draft.broken.length > 1 ? "" : "s"} right`, go: "third" };
    if (d.draft.after.length) return d.draft.joins.length
      ? { text: `Next: release it and move ${names(d.draft.joins)}`, go: "release" }
      : { text: "Next: release it. No team loses a call", go: "release" };
    return { text: "No team is ready for this version. Change its wording below, or drop it." };
  }
  if (!d.live) return { text: "Start here: read this call once, for all teams", go: "read" };
  const waiting = d.teams.filter((t) => !t.live && !t.feature && !on.includes(t.id));
  if (waiting.length) return { text: `Next: try the change ${waiting[0].name} asks for`, go: "second" };
  if (!d.teams.some((t) => t.feature)) return { text: "Next: build a new feature on the same read", go: "feature" };
  return { text: "Done: the teams share one read, and each keeps its own meaning." };
}
