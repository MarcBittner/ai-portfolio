import { GOALS } from "./data.js";
import { simulatedModel } from "./model.js";
import { execute } from "./orchestrator.js";
import type { Goal, Rule, Run } from "./types.js";

export interface RepeatReport {
  runs: { seed: number; status: Run["status"]; attempts: number; failedFirst: string[]; text: string }[];
  distinctWordings: number;
  published: number;
  passedFirstTry: number;
}

export async function repeat(goal: Goal, rules: Rule[], times: number, from: number): Promise<RepeatReport> {
  const runs = [];
  for (let i = 0; i < times; i++) {
    const run = await execute(goal, { seed: from + i, rules, repair: true, model: simulatedModel });
    runs.push({
      seed: run.seed,
      status: run.status,
      attempts: run.attempts.length,
      failedFirst: run.attempts[0].results.filter((r) => !r.passed).map((r) => r.id),
      text: run.attempts.at(-1)!.text,
    });
  }
  return {
    runs,
    distinctWordings: new Set(runs.map((r) => r.text)).size,
    published: runs.filter((r) => r.status === "published").length,
    passedFirstTry: runs.filter((r) => r.status === "published" && r.attempts === 1).length,
  };
}

export const SEEDS_PER_GOAL = 40;

export interface Score {
  published: number;
  total: number;
  failures: Record<string, number>;
}

async function score(rules: Rule[], repair: boolean): Promise<Score> {
  const out: Score = { published: 0, total: 0, failures: {} };
  for (const goal of GOALS) {
    for (let seed = 1; seed <= SEEDS_PER_GOAL; seed++) {
      const run = await execute(goal, { seed, rules, repair, model: simulatedModel });
      out.total++;
      if (run.status === "published") out.published++;
      for (const r of run.attempts.at(-1)!.results.filter((x) => !x.passed)) {
        out.failures[r.id] = (out.failures[r.id] ?? 0) + 1;
      }
    }
  }
  return out;
}

export interface EvalReport {
  oneShot: Score;
  withRepair: Score;
  verdict: "ship" | "hold";
  threshold: number;
  reason: string;
}

export const THRESHOLD = 0.9;

/** The release gate: the repair loop must publish at least THRESHOLD of runs and beat a single attempt. */
export async function evaluate(rules: Rule[]): Promise<EvalReport> {
  const oneShot = await score(rules, false);
  const withRepair = await score(rules, true);
  const rate = withRepair.published / withRepair.total;
  const ship = rate >= THRESHOLD && withRepair.published > oneShot.published;
  return {
    oneShot,
    withRepair,
    threshold: THRESHOLD,
    verdict: ship ? "ship" : "hold",
    reason: `${Math.round(rate * 100)}% of runs publish with repair; the bar is ${THRESHOLD * 100}%`,
  };
}
