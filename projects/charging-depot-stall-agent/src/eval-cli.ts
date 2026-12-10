import { runEval } from "./eval.ts";

const r = runEval();
console.log("label                  tp fp fn precision recall");
for (const d of r.detector)
  console.log(`${d.label.padEnd(22)} ${String(d.tp).padStart(2)} ${String(d.fp).padStart(2)} ${String(d.fn).padStart(2)} ${d.precision.toFixed(2).padStart(9)} ${d.recall.toFixed(2).padStart(6)}`);
console.log(`\naction gate: ${r.gate.filter((g) => g.accept === g.got).length}/${r.gate.length} cases as expected`);
for (const m of r.misses) console.log(`MISS ${m}`);
console.log(r.pass ? "PASS" : "FAIL");
process.exit(r.pass ? 0 : 1);
