import { gate, runEval } from "./evalrun";
import { Version } from "./extract";

const base = (process.env.BASELINE ?? "v2") as Version;
const cand = (process.env.CANDIDATE ?? "v2") as Version;
const r = runEval(cand);
for (const f of r.fields) console.log(`${f.field.padEnd(18)} P ${f.precision.toFixed(3)}  R ${f.recall.toFixed(3)}  F1 ${f.f1.toFixed(3)}`);
console.log(`overall            P ${r.overall.precision.toFixed(3)}  R ${r.overall.recall.toFixed(3)}  F1 ${r.overall.f1.toFixed(3)}`);
const g = gate(base, cand);
for (const c of g.checks.filter((x) => !x.pass)) console.log(`FAIL ${c.name} (${c.detail})`);
console.log(g.pass ? "gate: pass" : "gate: FAIL");
process.exit(g.pass ? 0 : 1);
