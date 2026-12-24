import type { Plan } from "./engine";
import type { PassLine, Project } from "./types";

/** The chance we accept of believing a wrong verdict. */
export const FOOLED = 0.1;
/** Fewer runs than this never fail an idea: one dropped reading is not a test. */
export const MIN_RUNS = 10;
const MAX_RUNS = 20_000;
const LOST = /^(timeout|timed out|lost|miss|missed|fail|failed|nan|null|none|error|x|-)$/i;
const NUMBER = /^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i;

/** One reading per run; null for a run that gave no reading at all. */
export type Run = number | null;

export function parseRuns(text: string): { runs: Run[]; errors: string[] } {
  const lines = text.split(/\r?\n/).map((l) => l.trim());
  const filled = lines.filter(Boolean);
  if (!filled.length) return { runs: [], errors: ["The log is empty."] };
  const read = (word: string): Run | undefined => {
    const w = word.trim().replace(/^"|"$/g, "");
    return LOST.test(w) ? null : NUMBER.test(w) ? Number(w) : undefined;
  };
  const fields = (line: string) => line.split(/[\t;,]/);
  if (filled.length === 1) {
    const words = filled[0].split(/[\s;]+/).filter(Boolean).map(read);
    if (words.every((w) => w !== undefined)) return { runs: words as Run[], errors: [] };
  }
  const first = lines.findIndex(Boolean);
  const header = filled.length > 1 && read(fields(filled[0]).pop()!) === undefined && !/\d/.test(filled[0]);
  const runs: Run[] = [];
  const errors: string[] = [];
  lines.forEach((line, i) => {
    if (!line || (header && i === first)) return;
    if (!header && /^[-+]?\d+,\d+$/.test(line)) {
      errors.push(`Line ${i + 1}: “${line}” could be a decimal or two columns. Use a point, or add a header line.`);
      return;
    }
    const value = read(fields(line).pop()!);
    if (value === undefined) errors.push(`Line ${i + 1}: “${line.slice(0, 40)}” is neither a reading nor a lost run.`);
    else runs.push(value);
  });
  if (runs.length > MAX_RUNS) errors.push(`A log can hold at most ${MAX_RUNS.toLocaleString("en-US")} runs.`);
  return { runs, errors };
}

/** Chance of `misses` or fewer in `total` runs when each run misses with chance `rate`. */
function atMostMisses(misses: number, total: number, rate: number): number {
  let logTerm = total * Math.log1p(-rate);
  let sum = Math.exp(logTerm);
  for (let k = 1; k <= misses; k++) {
    logTerm += Math.log((total - k + 1) / k) + Math.log(rate) - Math.log1p(-rate);
    sum += Math.exp(logTerm);
  }
  return Math.min(1, sum);
}

export interface Verdict {
  verdict: "works" | "fails" | "open";
  inside: number;
  total: number;
  /** Clean runs still wanted before the part can pass. */
  needed: number;
}

export function judgeTally(inside: number, total: number, pass: PassLine): Verdict {
  const rate = 1 - pass.share / 100;
  const misses = total - inside;
  if (atMostMisses(misses, total, rate) <= FOOLED) return { verdict: "works", inside, total, needed: 0 };
  const unsure = (more: number) => atMostMisses(misses, total + more, rate) > FOOLED;
  let low = 0;
  let needed = 1;
  while (unsure(needed)) [low, needed] = [needed, needed * 2];
  while (needed - low > 1) {
    const middle = (low + needed) >> 1;
    if (unsure(middle)) low = middle;
    else needed = middle;
  }
  const thisBad = misses ? 1 - atMostMisses(misses - 1, total, rate) : 1;
  return { verdict: total >= MIN_RUNS && thisBad <= FOOLED ? "fails" : "open", inside, total, needed };
}

export function countInside(runs: Run[], pass: PassLine): number {
  return runs.filter((r) => r !== null && (pass.atMost ? r <= pass.limit : r >= pass.limit)).length;
}

export const judge = (runs: Run[], pass: PassLine) => judgeTally(countInside(runs, pass), runs.length, pass);

/** The test the same person has to finish first, or null. */
export function waitsFor(plan: Plan, part: string): string | null {
  const slot = plan.tests.find((t) => t.part === part);
  const first = slot && plan.tests.find((t) => t.person === slot.person);
  return first && first !== slot ? first.part : null;
}

export function recordResult(p: Project, name: string, runs: Run[], plan: Plan): Project {
  const part = p.parts.find((x) => x.name === name)!;
  const u = part.unknown!;
  const slot = plan.tests.find((t) => t.part === name);
  const who = slot && p.people.find((x) => x.name === slot.person)!;
  const inside = countInside(runs, u.pass) + (part.tally?.inside ?? 0);
  const total = runs.length + (part.tally?.total ?? 0);
  const result = judgeTally(inside, total, u.pass);
  const { lock: _, ...rest } = part;
  const next = {
    ...rest,
    notBefore: slot ? slot.end : p.today,
    spent: (part.spent ?? 0) + (who ? u.testDays * who.rate + u.testCost : 0),
    tally: { inside, total },
    lastResult: `${inside} of ${total} runs were inside ${u.pass.limit} ${u.pass.unit}`.trim(),
  };
  const more = Math.min(90, Math.ceil(result.needed / u.pass.runsPerDay));
  return {
    ...p,
    parts: p.parts.map((x) =>
      x !== part
        ? x
        : result.verdict === "open"
          ? { ...next, unknown: { ...u, testDays: more, testLead: 0, testCost: 0 } }
          : { ...next, settled: result.verdict },
    ),
    people: p.people.map((x) => (x === who ? { ...x, from: slot!.end } : x)),
  };
}
