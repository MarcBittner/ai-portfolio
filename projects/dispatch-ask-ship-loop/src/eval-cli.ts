import { runEval } from "./eval";

const r = runEval();
for (const [title, rows] of [["scope-fact detection", r.gaps], ["review rules", r.review]] as const) {
  console.log(`\n${title}`);
  for (const c of rows) console.log(`  ${c.name.padEnd(16)} precision ${c.precision.toFixed(2)}  recall ${c.recall.toFixed(2)}  (tp ${c.tp} fp ${c.fp} fn ${c.fn})`);
}
console.log(`\nregression gate (precision and recall >= 0.90 per class): ${r.pass ? "PASS" : "FAIL"}`);
process.exit(r.pass ? 0 : 1);
