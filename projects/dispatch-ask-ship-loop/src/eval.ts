import { LABELLED_ASKS, PATCHES } from "./data";
import { presentFacts } from "./gaps";
import { reviewCode, RULES } from "./review";
import { FACTS } from "./types";

export interface ClassRow { name: string; tp: number; fp: number; fn: number; precision: number; recall: number }
export interface EvalReport { gaps: ClassRow[]; review: ClassRow[]; pass: boolean }

const ratio = (a: number, b: number) => (b === 0 ? 1 : Math.round((a / b) * 1000) / 1000);

function score(name: string, pairs: [boolean, boolean][]): ClassRow {
  let tp = 0, fp = 0, fn = 0;
  for (const [pred, gold] of pairs) { if (pred && gold) tp++; else if (pred) fp++; else if (gold) fn++; }
  return { name, tp, fp, fn, precision: ratio(tp, tp + fp), recall: ratio(tp, tp + fn) };
}

export function runEval(): EvalReport {
  const preds = LABELLED_ASKS.map((a) => new Set(presentFacts(a.text)));
  const gaps = FACTS.map((f) => score(f, LABELLED_ASKS.map((a, i) => [preds[i].has(f), a.present.includes(f)])));
  const flags = PATCHES.map((p) => new Set(reviewCode(p.code)));
  const review = Object.keys(RULES).map((r) => score(r, PATCHES.map((p, i) => [flags[i].has(r), p.flaws.includes(r)])));
  const pass = [...gaps, ...review].every((r) => r.precision >= 0.9 && r.recall >= 0.9);
  return { gaps, review, pass };
}
