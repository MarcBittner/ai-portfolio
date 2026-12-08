import { Case, EVAL_SET } from "./evalset";
import { Spec } from "./measures";
import { guard, ruleParse } from "./query";
import { same } from "./pipeline";

export interface ClassScore { cls: string; n: number; correct: number; accuracy: number; floor: number | null; pass: boolean }
export interface EvalReport { total: number; correct: number; classes: ClassScore[]; failures: { q: string; cls: string; got: string }[]; pass: boolean }

export const FLOORS: Record<string, number | null> = { direct: 1, filtered: 1, refusal: 1, out_of_scope: 1, paraphrase: null };

function outcome(q: string): Spec | "refuse" | "abstain" {
  if (guard(q)) return "refuse";
  return ruleParse(q).spec ?? "abstain";
}

function matches(c: Case, got: Spec | "refuse" | "abstain"): boolean {
  if (typeof c.expect === "string" || typeof got === "string") return c.expect === got;
  return same(c.expect, got);
}

export function runEval(): EvalReport {
  const by = new Map<string, { n: number; ok: number }>();
  const failures: EvalReport["failures"] = [];
  for (const c of EVAL_SET) {
    const got = outcome(c.q);
    const ok = matches(c, got);
    const e = by.get(c.cls) ?? { n: 0, ok: 0 };
    e.n++;
    if (ok) e.ok++;
    else failures.push({ q: c.q, cls: c.cls, got: typeof got === "string" ? got : JSON.stringify(got) });
    by.set(c.cls, e);
  }
  const classes = [...by.entries()].map(([cls, e]) => {
    const floor = FLOORS[cls] ?? null;
    const accuracy = Math.round((e.ok / e.n) * 1000) / 1000;
    return { cls, n: e.n, correct: e.ok, accuracy, floor, pass: floor === null || accuracy >= floor };
  });
  return { total: EVAL_SET.length, correct: classes.reduce((a, c) => a + c.correct, 0), classes, failures, pass: classes.every((c) => c.pass) };
}
