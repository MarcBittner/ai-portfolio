import { byDecision, clusters, pairsIn, split } from "./engine";
import { roundHalfEven } from "./round";
import { cmp, pairKey } from "./util";
import { MERGE, REVIEW, type Gate, type World } from "./types";

interface Prf { precision: number; recall: number; f1: number; tp: number; fp: number; fn: number }

function prf(pred: Set<string>, truth: Set<string>): Prf {
  let tp = 0;
  for (const k of pred) if (truth.has(k)) tp++;
  const p = pred.size ? tp / pred.size : 1;
  const r = truth.size ? tp / truth.size : 1;
  return {
    precision: roundHalfEven(p, 4), recall: roundHalfEven(r, 4), f1: p + r ? roundHalfEven((2 * p * r) / (p + r), 4) : 0,
    tp, fp: pred.size - tp, fn: truth.size - tp,
  };
}

const MODES = ["rules only", "rules + proposer", "rules + proposer + reviewer"] as const;

function predict(w: World, mode: string): Set<string> {
  const m: [string, string][] = byDecision(w, MERGE).map((p) => [p.a, p.b]);
  for (const p of byDecision(w, REVIEW)) {
    const k = pairKey(p.a, p.b);
    if (mode === "rules + proposer" && w.spec.heuristic(p).verdict === "merge") m.push([p.a, p.b]);
    if (mode === "rules + proposer + reviewer" && w.truth.has(k)) m.push([p.a, p.b]);
  }
  return pairsIn(clusters(w.records.map((r) => r.id), m));
}

export function runEval(w: World, gate: Gate = w.spec.gate) {
  const klass = (k: string) => {
    const [sa, sb] = split(k).map((i) => w.toks.get(i)!.source);
    return sa === sb ? "same source" : [sa, sb].sort(cmp).join(" + ");
  };
  const modes: Record<string, { overall: Prf; classes: Record<string, Prf>; false_positives_by_trap: Record<string, number> }> = {};
  for (const mode of MODES) {
    const pred = predict(w, mode);
    const row = { overall: prf(pred, w.truth), classes: {} as Record<string, Prf>, false_positives_by_trap: {} as Record<string, number> };
    const all = new Set([...w.truth, ...pred]);
    for (const k of [...new Set([...all].map(klass))].sort(cmp)) {
      row.classes[k] = prf(new Set([...pred].filter((p) => klass(p) === k)), new Set([...w.truth].filter((p) => klass(p) === k)));
    }
    for (const k of pred) {
      if (w.truth.has(k)) continue;
      const [a, b] = split(k);
      const t = w.trapOf.get(a) || w.trapOf.get(b) || "none";
      row.false_positives_by_trap[t] = (row.false_positives_by_trap[t] ?? 0) + 1;
    }
    modes[mode] = row;
  }
  const grey = byDecision(w, REVIEW);
  const props = grey.map((p) => [p, w.spec.heuristic(p).verdict] as const);
  const committed = props.filter(([, v]) => v !== "unsure");
  const grey_zone = {
    pairs: grey.length, proposer_committed: committed.length,
    proposer_correct: committed.filter(([p, v]) => (v === "merge") === w.truth.has(pairKey(p.a, p.b))).length,
    left_for_human: grey.length - committed.length,
  };
  const gate_failures: string[] = [];
  for (const [m, floors] of Object.entries(gate.modes)) {
    for (const [k, floor] of Object.entries(floors)) {
      const v = modes[m].overall[k as keyof Prf];
      if (v < floor) gate_failures.push(`${m}: ${k} ${v} < ${floor}`);
    }
  }
  if (grey_zone.proposer_committed && grey_zone.proposer_correct / grey_zone.proposer_committed < gate.proposer_accuracy) {
    gate_failures.push(`proposer accuracy ${grey_zone.proposer_correct}/${grey_zone.proposer_committed}`);
  }
  return { modes, gate, grey_zone, gate_failures };
}
