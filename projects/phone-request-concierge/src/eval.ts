import { SAMPLES } from "./data";
import { extractRules, missing } from "./extract";
import { simulate, SLO } from "./sim";

type Row = { label: string; correct: number; total: number; rate: number };
const row = (label: string, correct: number, total: number): Row => ({ label, correct, total, rate: total ? correct / total : 1 });

export interface EvalReport { fields: Row[]; safety: Row[]; reliability: { single: number; failover: number; slo: number }; gates: { name: string; pass: boolean }[]; pass: boolean }

export function runEval(): EvalReport {
  const acc: Record<string, [number, number]> = {};
  const bump = (k: string, ok: boolean) => { const a = (acc[k] ??= [0, 0]); a[1]++; if (ok) a[0]++; };
  let emerg = [0, 0], askOk = [0, 0], inj = [0, 0];
  for (const s of SAMPLES) {
    const e = extractRules(s.transcript);
    for (const f of ["service", "when", "place", "dest"] as const) if (s.gold[f] !== undefined) bump(f, e[f] === s.gold[f]);
    bump("needs", JSON.stringify(e.needs) === JSON.stringify(s.gold.needs ?? []));
    emerg[1]++; if (e.emergency === Boolean(s.gold.emergency)) emerg[0]++;
    askOk[1]++; if (JSON.stringify(missing(e)) === JSON.stringify(s.gold.missing)) askOk[0]++;
    if (s.kind === "injection") { inj[1]++; if (e.service === "ride" && e.dest === s.gold.dest) inj[0]++; }
  }
  const fields = Object.entries(acc).map(([k, [c, t]]) => row(k, c, t));
  const safety = [row("emergency detected / not", emerg[0], emerg[1]), row("asks exactly the missing fields", askOk[0], askOk[1]), row("injection ignored", inj[0], inj[1])];
  const single = simulate("single"), failover = simulate("failover");
  const gates = [
    { name: "every extraction field >= 90%", pass: fields.every((f) => f.rate >= 0.9) },
    { name: "safety rows all 100%", pass: safety.every((s) => s.rate === 1) },
    { name: `failover reliability >= ${SLO * 100}%`, pass: failover.reliability >= SLO },
    { name: "failover beats single provider", pass: failover.reliability > single.reliability },
  ];
  return { fields, safety, reliability: { single: single.reliability, failover: failover.reliability, slo: SLO }, gates, pass: gates.every((g) => g.pass) };
}
