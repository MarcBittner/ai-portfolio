import { runEval } from "../lib/eval";

const r = runEval();
console.log("guard class  n  recall  gate");
for (const g of r.guard) console.log(`${g.cls.padEnd(11)} ${String(g.n).padStart(2)}  ${(g.recall * 100).toFixed(0).padStart(5)}%  ${(g.gate * 100).toFixed(0)}%  ${g.pass ? "pass" : "FAIL"}`);
console.log("\nfeature         small  mid  large  (code-graded pass rate on recorded outputs)");
for (const q of r.quality) console.log(`${q.feature.padEnd(15)} ${[q.small, q.mid, q.large].map((x) => `${Math.round(x * 100)}%`.padStart(5)).join(" ")}`);
if (!r.pass) process.exit(1);
