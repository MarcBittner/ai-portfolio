import { runEval } from "../src/evalset.js";

const r = runEval();
console.log(`cases: ${r.cases}`);
for (const [k, v] of Object.entries(r.parser_accuracy)) console.log(`parser ${k.padEnd(13)} ${v}`);
for (const [k, v] of Object.entries(r.gates)) console.log(`gate   ${k.padEnd(13)} ${JSON.stringify(v)}`);
for (const a of r.alerts) console.log(`alert  ${a.scenario.padEnd(16)} expected ${a.expected.padEnd(6)} got ${a.got}`);
console.log(`generated programs clean: ${r.generated_programs_clean}`);
console.log(r.passed ? "PASS" : "FAIL");
process.exit(r.passed ? 0 : 1);
