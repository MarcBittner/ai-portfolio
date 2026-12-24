import type { Answers, Compared, Result, StepId } from "./types";

export const STEP_IDS: StepId[] = ["read", "date", "route", "plan", "gate"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function day(iso: string | null, year = false): string {
  if (!iso) return "none";
  const [y, m, d] = iso.split("-").map(Number);
  return `${d} ${MONTHS[m - 1]}${year ? ` ${y}` : ""}`;
}

export const list = (items: string[]) =>
  items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`;

/** What the office was told, in one line. */
export function outcome(a: Answers): string {
  if (a.gate.decision === "hold") return "held for a person";
  return `${a.route.lead ?? "no office"}, due ${day(a.date.due)}, internal ${day(a.plan.internal)}`;
}

export function answerText(step: StepId, a: Answers[StepId], reasons: Record<string, string>): string[] {
  if (step === "read") {
    const r = a as Answers["read"];
    return [`Suspense: ${r.suspense ? `"${r.suspense}"` : "none"}`, `Lead: ${r.lead ?? "none"}`,
      ...(r.coords.length ? [`Coordinate: ${r.coords.join(", ")}`] : []), `Marking: ${r.marking}`];
  }
  if (step === "date") return [`Due ${day((a as Answers["date"]).due, true)}`];
  if (step === "route") {
    const r = a as Answers["route"];
    return [`Lead ${r.lead === "?" ? "not in table" : r.lead ?? "none"}`,
      ...(r.coords.length ? [`Coordinate ${r.coords.map((c) => (c === "?" ? "not in table" : c)).join(", ")}`] : [])];
  }
  if (step === "plan") return [`Internal date ${day((a as Answers["plan"]).internal, true)}`];
  const g = a as Answers["gate"];
  return g.decision === "release" ? ["Release"] : [`Hold: ${g.reasons.map((r) => reasons[r] ?? r).join("; ")}`];
}

export function diagnosis(r: Result, names: Record<StepId, string>): string {
  const step = (s: StepId) => `step ${STEP_IDS.indexOf(s) + 1} (${names[s]})`;
  const cap = (t: string) => t[0].toUpperCase() + t.slice(1);
  if (r.status === "right") return "Every step is right, also when it is tested alone.";
  if (r.status === "luck") {
    if (r.faults.length === 1) return `The outcome is right by luck: ${step(r.faults[0])} fails when it is tested alone.`;
    return `The outcome is right by luck: the errors of ${list(r.faults.map(step))} cancel out. Repair one and the other shows.`;
  }
  if (r.broken.length > 1)
    return `${r.broken.length === 2 ? "Two" : r.broken.length} separate faults: ${list(r.broken.map(step))}. One repair will not be enough.`;
  const [cause] = r.broken;
  if (r.shows_in && r.shows_in !== cause) return `The error shows in ${step(r.shows_in)}, but ${step(cause)} made it.`;
  return `${cap(step(cause))} made the error.`;
}

export const CHANGE_TEXT: Record<Compared["change"], string> = {
  same: "", fixed: "Repaired", still_wrong: "Still wrong", caused: "Broken by draft", uncovered: "Hidden fault shows",
};

/** Cuts the memo into plain and marked pieces. */
export function marks(memo: string, said: string | null, right: string | null): { text: string; mark?: "said" | "right" }[] {
  const spots: { at: number; text: string; mark: "said" | "right" }[] = [];
  const add = (text: string | null, mark: "said" | "right") => {
    const at = text ? memo.toLowerCase().indexOf(text.toLowerCase()) : -1;
    if (text && at >= 0 && !spots.some((s) => at < s.at + s.text.length && s.at < at + text.length))
      spots.push({ at, text: memo.slice(at, at + text.length), mark });
  };
  add(right, "right");
  if (said !== right) add(said, "said");
  spots.sort((a, b) => a.at - b.at);
  const out: { text: string; mark?: "said" | "right" }[] = [];
  let from = 0;
  for (const s of spots) {
    out.push({ text: memo.slice(from, s.at) }, { text: s.text, mark: s.mark });
    from = s.at + s.text.length;
  }
  out.push({ text: memo.slice(from) });
  return out.filter((p) => p.text);
}

export function newest(versions: string[]): string {
  const key = (v: string) => v.split(".").map((n) => n.padStart(7, "0")).join(".");
  return versions.reduce((a, b) => (key(b) > key(a) ? b : a));
}
