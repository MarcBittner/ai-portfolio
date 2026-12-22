import { check } from "./checks.js";
import { aggregate } from "./data.js";
import { simulatedModel, type Model } from "./model.js";
import type { Attempt, Goal, Rule, Run, RunEvent } from "./types.js";

export const MAX_REPAIRS = 2;

export interface Options {
  seed: number;
  rules: Rule[];
  repair: boolean;
  model: Model;
}

/** The order of the agents and the stop condition are code; only the writer is a model. */
export async function* orchestrate(goal: Goal, { seed, rules, repair, model }: Options): AsyncGenerator<RunEvent> {
  yield { type: "agent", agent: "planner", message: `Plan: ${goal.metric} by ${goal.groupBy}, Q3 against Q2` };
  yield { type: "handoff", from: "planner", to: "analyst", carries: "metric, grouping, filter" };

  const table = aggregate(goal);
  yield { type: "agent", agent: "analyst", message: `Computed ${table.rows.length} rows with code, not a model` };
  yield { type: "table", table };
  yield { type: "handoff", from: "analyst", to: "writer", carries: `table and ${rules.length} remembered rule(s)` };

  const attempts: Attempt[] = [];
  const limit = repair ? MAX_REPAIRS + 1 : 1;
  for (let n = 1; n <= limit; n++) {
    const last = attempts.at(-1);
    const request = { goal, table, rules, findings: last?.results ?? [], previous: last?.text, seed, attempt: n };
    yield { type: "agent", agent: "writer", message: n === 1 ? "Writing the summary" : `Repairing, attempt ${n}` };
    let text: string;
    let source = model.source;
    try {
      text = await model.write(request);
    } catch (error) {
      yield { type: "agent", agent: "writer", message: `Model failed (${(error as Error).message}); using the simulated writer` };
      source = "simulated";
      text = await simulatedModel.write(request);
    }
    yield { type: "draft", attempt: n, text, source };
    yield { type: "handoff", from: "writer", to: "checker", carries: "draft" };

    const results = check(text, table, rules);
    attempts.push({ text, results });
    const failed = results.filter((r) => !r.passed);
    yield { type: "agent", agent: "checker", message: failed.length ? `${failed.length} check(s) failed` : "All checks passed" };
    yield { type: "checks", attempt: n, results };
    if (!failed.length || n === limit) break;
    yield { type: "handoff", from: "checker", to: "writer", carries: failed.map((f) => f.detail).join("; ") };
  }

  const published = attempts.at(-1)!.results.every((r) => r.passed);
  const run: Run = { goalId: goal.id, seed, status: published ? "published" : "held", table, attempts };
  yield { type: "done", run };
}

export async function execute(goal: Goal, options: Options): Promise<Run> {
  for await (const event of orchestrate(goal, options)) {
    if (event.type === "done") return event.run;
  }
  throw new Error("run ended without a result");
}
