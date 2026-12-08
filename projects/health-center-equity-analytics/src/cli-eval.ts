import { runEval } from "./evalrun";

const r = runEval();
for (const c of r.classes) console.log(`${c.cls.padEnd(13)} ${c.correct}/${c.n}  ${(c.accuracy * 100).toFixed(1)}%  floor ${c.floor === null ? "none (needs the model)" : c.floor * 100 + "%"}  ${c.pass ? "ok" : "FAIL"}`);
console.log(`rule parser: ${r.correct}/${r.total}; regression gate ${r.pass ? "PASS" : "FAIL"}`);
for (const f of r.failures) console.log(`  miss [${f.cls}] ${f.q}`);
process.exit(r.pass ? 0 : 1);
