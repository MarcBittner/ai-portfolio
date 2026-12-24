import type { Fix, Plan, State } from "./types";

export const MAX_WEEKS = 60;

export const w = (n: number) => `${n} week${n === 1 ? "" : "s"}`;

const COUNTRY: Record<string, string> = { us: "US", ca: "Canada" };
export const places = (codes: string[]) => list(codes.map((c) => COUNTRY[c] ?? c.toUpperCase()));

export const list = (xs: string[]) =>
  xs.length < 2 ? (xs[0] ?? "") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`;

export function readWeeks(text: string): number | string {
  const n = Number(text.trim().replace(",", "."));
  if (!text.trim() || !Number.isFinite(n)) return "Type a number of weeks.";
  if (n < 0 || n > MAX_WEEKS) return `Between 0 and ${MAX_WEEKS} weeks.`;
  if (n * 2 !== Math.round(n * 2)) return "Whole or half weeks only.";
  return n;
}

/** What the last change did to the advice, in one or two sentences. */
export function whatChanged(before: Plan, after: Plan, fixes: Fix[]): string {
  const name = (id: string) => fixes.find((f) => f.id === id)?.name ?? id;
  if (!after.feasible) return "";
  const go = (p: Plan) => p.projects.filter((r) => r.decision === "go").map((r) => r.name);
  const [was, now] = [go(before), go(after)];
  const joins = now.filter((n) => !was.includes(n));
  const drops = was.filter((n) => !now.includes(n));
  const out: string[] = [];
  if (before.build.join() !== after.build.join())
    out.push(after.build.length
      ? `The build changed: now ${list(after.build.map(name))}${before.build.length ? `, not ${list(before.build.map(name))}` : ""}.`
      : `Building once no longer pays: ${list(before.build.map(name))} dropped.`);
  if (joins.length) out.push(`Now goes live: ${list(joins)}.`);
  if (drops.length) out.push(`No longer goes live: ${list(drops)}.`);
  if (!out.length) return before.hours === after.hours ? "The advice stays the same." : "Same projects, new hours.";
  return out.join(" ");
}

export function savedState(raw: string | null, sample: State): State {
  try {
    const s = JSON.parse(raw ?? "") as State;
    const costsFit = Object.keys(sample.costs).every(
      (k) => Number.isFinite(s.costs[k].build) && Number.isFinite(s.costs[k].adopt));
    const projectsFit = Array.isArray(s.projects) && s.projects.every(
      (p) => typeof p.id === "string" && typeof p.text === "string" && ["plan", "must", "hold"].includes(p.choice));
    if (costsFit && projectsFit && Object.keys(s.costs).length === Object.keys(sample.costs).length
      && typeof s.weeks === "number" && typeof readWeeks(String(s.weeks)) === "number") return s;
  } catch { /* nothing saved, or saved by an older version */ }
  return { weeks: sample.weeks, costs: sample.costs, projects: sample.projects };
}

export const STARTER = `name: New project
hours_returned_per_week: 50
clients: 10
data_stays_in: [us]
components:
  - {id: nurse, name: Nurse, kind: person, run_by: us, runs_in: [us]}
  - {id: helper, name: Helper, kind: agent, run_by: us, runs_in: [us]}
  - {id: ehr, name: Health record, kind: records, run_by: us, runs_in: [us], holds_patient_data: true}
  - {id: model, name: Cloud model service, kind: model, run_by: supplier, agreement: true, runs_in: [us]}
flows:
  - {from: nurse, to: helper, fields: [question], auth: person}
  - {from: ehr, to: helper, fields: [note_text], auth: workload}
  - {from: helper, to: model, fields: [prompt], auth: workload}
  - {from: model, to: helper, fields: [completion], auth: workload}
`;

export function newProject(taken: string[]): string {
  let n = 1;
  while (taken.some((t) => t.startsWith(`name: ${n === 1 ? "New project" : `New project ${n}`}\n`))) n++;
  return n === 1 ? STARTER : STARTER.replace("New project", `New project ${n}`);
}
