export type Line = {
  word: "up" | "down" | "no clear change" | "hidden" | "new series"; method: string; people: number;
  change: number | null; low: number | null; high: number | null;
};
export type Check = { name: string; state: "ok" | "no" | "wait" | "bad"; text: string };
export type Cell = {
  id: string; work: string; skill: string; verdict: string; label: string; say: string; checks: Check[];
  ready: boolean; released: boolean; need: number | null;
  job: { kind: string; todo: number; done: number; cost: number } | null;
  shift: { mean: number; low: number; high: number; n: number } | null;
  bridge: { a: number; b: number; worst: string; miss: number; parts: Record<string, number> } | null;
  lines: { customer: string; raw: Line; plan: Line | null }[];
};
export type Run = { cell: string; kind: string; done: number };
export type State = {
  csv: string | null; start: number | null; tolerance: number; price: number; runs: Run[]; released: string[];
};
export type CheckResult = {
  same: number; of: number; other: { cell: string; customer: string; plan: Line; right: Line }[];
  kept: number; advice: { wrong: number; of: number };
};
export type View = {
  sample: boolean; start: number; last: number; works: string[]; skills: string[]; customers: string[];
  people: number; scores: number; cells: Cell[]; lead: { cell: string; customer: string } | null;
  spent: { scores: number; cost: number }; check: CheckResult | null;
};
export type Trial = {
  wrong: { cell: string; customer: string; raw: Line; right: Line }[]; of: number;
  advice: { wrong: number; of: number } | null;
};
export type Point = { week: number; v3: number | null; v4: number | null; bridged: number | null };
export type Detail = { series: Record<string, Point[]>; pairs: [number, number][]; one_bridge_miss: number | null };

export const FRESH: State = { csv: null, start: null, tolerance: 3, price: 0.05, runs: [], released: [] };

export const signed = (x: number) => (x < 0 ? "−" : "+") + Math.abs(x).toFixed(1);
export const money = (x: number) => "$" + x.toFixed(2);

export function sentence(line: Line): string {
  if (line.word === "hidden") return "Hidden, fewer than 5 people";
  if (line.word === "new series") return "New series, no comparison";
  const word = { up: "Up", down: "Down", "no clear change": "No clear change" }[line.word];
  return `${word} ${signed(line.change!)}`;
}

export function runLabel(cell: Cell): string {
  const job = cell.job!;
  const left = job.todo - job.done;
  const what = { more: "Score more people with v4", rescore: "Score the old weeks with v4", keep: "Score the new weeks with v3" }[job.kind];
  return `${job.done ? "Go on: " : ""}${what} (${left} scores)`;
}

/** The one thing to press next, in the order a reader needs it. */
export function nextStep(view: View, tried: boolean): { text: string; cell?: string } {
  const open = view.cells.filter((c) => !c.released);
  const ready = open.filter((c) => c.ready);
  if (!tried && !view.cells.some((c) => c.released)) return { text: "Start here: press “Try v4 everywhere, on a copy”." };
  if (ready.length) return { text: "Next: press “Release what is ready”." };
  const run = view.sample && (open.find((c) => c.job && c.job.done > 0) ?? open.find((c) => c.job && c.job.todo > 0));
  if (run) return { text: `Next: open “${run.skill}, ${run.work}” and run its scores.`, cell: run.id };
  if (open.length) return { text: "What is left needs new scores or ratings. Open a held skill to see which." };
  return { text: "Every skill is decided. Open one and write the note to its leaders." };
}

const sessions = (csv: string) => {
  const [head, ...rows] = csv.trim().split(/\r?\n/).map((l) => l.split(","));
  const at = head.findIndex((h) => h.trim().toLowerCase() === "session");
  return new Set(rows.map((r) => (r[at] ?? "").trim()));
};

/** The first held week for a pasted table. The same sessions pasted again keep their week: once the missing v3 scores
 *  are filled in, the table itself no longer shows which weeks were held. */
export function startFor(old: State, csv: string): number | null {
  if (old.csv === null) return null;
  const a = sessions(old.csv), b = sessions(csv);
  return a.size === b.size && [...a].every((s) => b.has(s)) ? old.start : null;
}

export function restore(text: string | null): State {
  try {
    const got = JSON.parse(text ?? "");
    if (typeof got !== "object" || got === null || !Array.isArray(got.runs) || !Array.isArray(got.released)) return FRESH;
    return {
      csv: typeof got.csv === "string" ? got.csv : null, start: Number.isInteger(got.start) ? got.start : null,
      tolerance: Number(got.tolerance) || 3, price: Number.isFinite(got.price) ? got.price : 0.05,
      runs: got.runs, released: got.released,
    };
  } catch {
    return FRESH;
  }
}
