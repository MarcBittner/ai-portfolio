import { DOCS } from "./docs";
import { extractRules, leftovers, Version } from "./extract";
import { Field, FIELDS } from "./types";

export interface FieldScore { field: Field; tp: number; fp: number; fn: number; precision: number; recall: number; f1: number }
export interface EvalReport {
  version: Version;
  docs: number;
  fields: FieldScore[];
  overall: { tp: number; fp: number; fn: number; precision: number; recall: number; f1: number };
  routing: { docsWithLeftovers: number; naiveCalls: number; hybridCalls: number; missedGoldFields: number; routedGoldFields: number };
  errors: { doc: string; field: Field; gold: string; got: string }[];
}

const ratio = (a: number, b: number) => (b === 0 ? 1 : a / b);
const r3 = (n: number) => Math.round(n * 1000) / 1000;
const f1 = (p: number, r: number) => (p + r === 0 ? 0 : (2 * p * r) / (p + r));

function score(tp: number, fp: number, fn: number) {
  const precision = ratio(tp, tp + fp);
  const recall = ratio(tp, tp + fn);
  return { tp, fp, fn, precision: r3(precision), recall: r3(recall), f1: r3(f1(precision, recall)) };
}

export function runEval(version: Version): EvalReport {
  const per: Record<string, { tp: number; fp: number; fn: number }> = {};
  for (const f of FIELDS) per[f] = { tp: 0, fp: 0, fn: 0 };
  const errors: EvalReport["errors"] = [];
  let docsWithLeftovers = 0;
  let missed = 0;
  let routed = 0;
  for (const d of DOCS) {
    const got = extractRules(d.text, version);
    const left = leftovers(d.text, got);
    if (left.length) docsWithLeftovers++;
    for (const f of FIELDS) {
      const gold = d.gold[f] ?? "";
      const val = got[f]?.value ?? "";
      const s = per[f];
      if (val && val === gold) s.tp++;
      else {
        if (val) { s.fp++; errors.push({ doc: d.id, field: f, gold, got: val }); }
        if (gold) {
          s.fn++;
          if (!val) { missed++; if (left.includes(f)) routed++; else errors.push({ doc: d.id, field: f, gold, got: "(missed, not routed)" }); }
        }
      }
    }
  }
  const sum = FIELDS.reduce((a, f) => ({ tp: a.tp + per[f].tp, fp: a.fp + per[f].fp, fn: a.fn + per[f].fn }), { tp: 0, fp: 0, fn: 0 });
  return {
    version,
    docs: DOCS.length,
    fields: FIELDS.map((f) => ({ field: f, ...score(per[f].tp, per[f].fp, per[f].fn) })),
    overall: score(sum.tp, sum.fp, sum.fn),
    routing: { docsWithLeftovers, naiveCalls: DOCS.length, hybridCalls: docsWithLeftovers, missedGoldFields: missed, routedGoldFields: routed },
    errors,
  };
}

export interface Gate { pass: boolean; checks: { name: string; pass: boolean; detail: string }[]; baseline: EvalReport; candidate: EvalReport }

export function gate(baseline: Version, candidate: Version): Gate {
  const b = runEval(baseline);
  const c = runEval(candidate);
  const checks: Gate["checks"] = [];
  for (const cf of c.fields) {
    const bf = b.fields.find((x) => x.field === cf.field)!;
    const drop = r3(bf.precision - cf.precision);
    checks.push({ name: `${cf.field}: precision does not drop more than 0.02`, pass: drop <= 0.02, detail: `${bf.precision} -> ${cf.precision}` });
  }
  checks.push({ name: "overall F1 does not drop", pass: c.overall.f1 >= b.overall.f1, detail: `${b.overall.f1} -> ${c.overall.f1}` });
  checks.push({ name: "overall precision stays at 0.95 or above", pass: c.overall.precision >= 0.95, detail: String(c.overall.precision) });
  return { pass: checks.every((x) => x.pass), checks, baseline: b, candidate: c };
}
