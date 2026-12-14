import { runEval } from "../lib/eval";

const r = runEval();
console.log(`keyword baseline on ${r.n} labelled sentences`);
for (const c of r.perRule) console.log(`${c.rule} precision ${c.precision} recall ${c.recall} (tp ${c.tp} fp ${c.fp} fn ${c.fn})`);
console.log(`macro precision ${r.macroPrecision} recall ${r.macroRecall}; gate ${r.gate.pass ? "PASS" : "FAIL"}`);
process.exit(r.gate.pass ? 0 : 1);
