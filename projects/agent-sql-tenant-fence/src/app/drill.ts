import type { PlantedBug } from "../core/guard.ts";
import { checkPolicy, type Catalog, type Policy } from "../core/policy.ts";
import type { Caller } from "../core/ports.ts";
import { CASES, type Case } from "./cases.ts";
import { randomQuery, randomSource } from "./generate.ts";
import type { Runner } from "./run.ts";

export type DrillCase = Case & { result: "refused" | "same" | "different" | "undecided"; detail: string };
export type DrillResult = {
  cases: DrillCase[];
  random: { total: number; same: number; refused: number; undecided: number; different: number; examples: { sql: string; detail: string }[] };
  ms: number;
};

export class Drill {
  private queue: Promise<unknown> = Promise.resolve();
  private readonly runner: Runner;
  constructor(runner: Runner) {
    this.runner = runner;
  }

  /** One drill at a time, so visitors who press the button together do not slow each other's queries down. */
  start(caller: Caller, policy: Policy, catalog: Catalog, bug: PlantedBug, seed: number, count: number): Promise<DrillResult> {
    const mine = this.queue.then(() => this.go(caller, policy, catalog, bug, seed, count));
    this.queue = mine.catch(() => {});
    return mine;
  }

  private async go(caller: Caller, policy: Policy, catalog: Catalog, bug: PlantedBug, seed: number, count: number): Promise<DrillResult> {
    const started = Date.now();
    const cases: DrillCase[] = [];
    for (const c of CASES) cases.push({ ...c, ...(await this.runner.probe(c.sql, caller, policy, bug)) });

    const closed = new Set(checkPolicy(policy, catalog).filter((i) => i.level === "block").map((i) => i.table));
    const known = ["payouts", "payments", "payers", "merchants", "ach_returns", "return_codes"];
    const tables = known.filter((t) => policy.tables[t] && !closed.has(t) && Object.values(policy.tables[t].columns).some((c) => c !== "hide"));
    const random: DrillResult["random"] = { total: 0, same: 0, refused: 0, undecided: 0, different: 0, examples: [] };
    if (tables.length) {
      const r = randomSource(seed);
      for (; random.total < count; random.total++) {
        const sql = randomQuery(r, policy, tables);
        const p = await this.runner.probe(sql, caller, policy, bug);
        random[p.result]++;
        if (p.result === "different" && random.examples.length < 3) random.examples.push({ sql, detail: p.detail });
      }
    }
    return { cases, random, ms: Date.now() - started };
  }
}
