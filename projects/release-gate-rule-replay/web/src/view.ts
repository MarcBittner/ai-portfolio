import type { Advice, Costs, Escape, Kind, Release, ResultRow, Rule, Tables, Team, Totals, Work } from "./types";

export const PATHS: Record<Escape["path"], string> = {
  red: "A test was red, and it shipped",
  rerun: "Red first, green on a rerun",
  not_run: "The test did not run",
  no_test: "No test for this flow",
  green: "All green, the tests saw nothing",
};

export const RESULTS: Record<ResultRow["result"], string> = {
  passed: "passed", failed: "failed", rerun: "passed on rerun", blocked: "blocked", not_run: "not run",
};

export const MARKS: Record<Exclude<Kind, "waiting">, { sign: string; label: string }> = {
  clear: { sign: "·", label: "went out, no defect escaped" },
  good_held: { sign: "H", label: "good release, held for nothing" },
  stopped: { sign: "✓", label: "defect escaped then, held by this rule" },
  held_other: { sign: "!", label: "held for another reason, the defect not seen" },
  missed: { sign: "✕", label: "defect escaped, this rule misses it" },
};

export const ADVICE: Record<Advice, string> = {
  on: "Switch it on", repair: "Repair tests first", blind: "Stops none of its defects", off: "Leave it off",
};

export const PRESETS: { name: string; rule: Partial<Rule> }[] = [
  { name: "Hold every red or rerun", rule: { failed: true, reruns: "hold", unproven: false, scope: "changed" } },
  { name: "Excuse noisy tests", rule: { failed: true, reruns: "excuse", unproven: false, scope: "changed" } },
  { name: "Also ask for proof", rule: { failed: true, reruns: "excuse", unproven: true, scope: "changed" } },
];

export const isPreset = (rule: Rule, preset: Partial<Rule>) =>
  Object.entries(preset).every(([k, v]) => rule[k as keyof Rule] === v);

export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export const signed = (n: number) => (n > 0 ? `+${n}` : n < 0 ? `−${-n}` : "0");

export function teamReason(t: Team): string {
  const holds = plural(t.good_held, "good release");
  if (t.advice === "on") return `Stops ${t.stopped} of ${t.escapes}, holds ${holds}. ${signed(t.net)} hours.`;
  if (t.advice === "repair") return `Stops ${t.stopped} of ${t.escapes}, but ${plural(t.holds, "hold")} cost ${t.cost} hours to save ${t.saved}.`;
  if (t.advice === "blind") return `Stops 0 of ${t.escapes}, holds ${holds}.`;
  return `No escaped defect, holds ${holds}.`;
}

const DAY = 86_400_000;
const monday = (iso: string) => {
  const d = Date.parse(`${iso}T00:00:00Z`);
  return d - ((new Date(d).getUTCDay() + 6) % 7) * DAY;
};

/** The weeks from the first to the last release. More than 60 weeks are folded into the weeks that have one. */
export function weeksOf(releases: Pick<Release, "date">[]): string[] {
  const used = [...new Set(releases.map((r) => monday(r.date)))].sort((a, b) => a - b);
  const first = used[0];
  const last = used.at(-1);
  if (first === undefined || last === undefined) return [];
  const count = Math.round((last - first) / (7 * DAY)) + 1;
  const all = count > 60 ? used : Array.from({ length: count }, (_, i) => first + i * 7 * DAY);
  return all.map((t) => new Date(t).toISOString().slice(0, 10));
}

export const weekOf = (iso: string) => new Date(monday(iso)).toISOString().slice(0, 10);

export const shortDay = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });

/** What the visitor typed, or null when it is not a number this field can take. */
export function readNumber(text: string, min: number, max: number): number | null {
  const n = Number(text.trim().replace(",", "."));
  return text.trim() !== "" && Number.isFinite(n) && n >= min && n <= max ? n : null;
}

export function headline(t: Totals): string {
  const good = `${t.good_held} of ${t.good} good releases`;
  return `This rule would have stopped ${t.stopped} of ${plural(t.escapes, "escaped defect")} and held ${good} for nothing.`;
}

/** Saved work from an earlier visit, or null when any part of it is not usable. */
export function readSaved(text: string | null): Work | null {
  try {
    const w = JSON.parse(text ?? "") as { tables: Tables; rule: Rule; costs: Costs };
    const ok = (["releases", "results", "escapes"] as const).every((t) => typeof w.tables[t] === "string")
      && Array.isArray(w.rule.teams_off) && Array.isArray(w.rule.done) && typeof w.rule.hold_hours === "number"
      && typeof w.costs.days === "number";
    return ok ? w : null;
  } catch {
    return null;
  }
}
