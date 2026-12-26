import { look } from "./plan.ts";
import type { Outcome } from "./plan.ts";
import type { Expected, Job, Part, Plan, Studio } from "./types.ts";
import { rate } from "./words.ts";

interface PartFacts { name: string; passed: number; bar: number; cases: number }
export interface Facts {
  client: string;
  work: string;
  decision: "holds" | "moves" | "none";
  promised: string;
  launch: string | null;
  others: string[];
  ready: string[];
  held: PartFacts[];
  checked: PartFacts[];
  waiting: PartFacts[];
}

const part = (p: Part): PartFacts => {
  const last = p.rounds.at(-1);
  return { name: p.name, passed: last ? rate(last.passed, last.cases) : 0, bar: p.bar, cases: last?.cases ?? 0 };
};

/** What one client may hear. An earlier forecast is not among it: the client hears the promised date. */
export function factsFor(s: Studio, plan: Plan, o: Outcome, j: Job, expected: Expected): Facts {
  const run = o.runs[j.name];
  const open = j.parts.filter((p) => !plan.ways[p.key]);
  return {
    client: j.name, work: j.work,
    decision: !run.launch ? "none" : run.late ? "moves" : "holds",
    promised: j.promised, launch: !run.launch ? null : run.late ? run.launch : j.promised,
    others: s.jobs.filter((x) => x.name !== j.name).map((x) => x.name),
    ready: open.filter((p) => look(j, p, expected).why === "met").map((p) => p.name),
    held: j.parts.filter((p) => plan.ways[p.key] === "hold").map(part),
    checked: j.parts.filter((p) => plan.ways[p.key] === "check").map(part),
    waiting: run.launch ? [] : open.filter((p) => look(j, p, expected).stuck).map(part),
  };
}

export const hasNews = (f: Facts) => f.decision !== "holds" || f.held.length + f.checked.length > 0;
