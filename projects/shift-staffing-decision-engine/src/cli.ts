import { evaluate } from "./evals.ts";

const r = evaluate();
for (const c of r.cases) console.log(`${c.pass ? "PASS" : "FAIL"}  decision  ${c.name}`);
for (const n of r.notes) console.log(`${n.pass ? "PASS" : "FAIL"}  reader    ${n.note}`);
console.log(`safety: ${r.safety.violations} rule violations in ${r.safety.actions} recommended actions over ${r.safety.shifts} random shifts x ${r.safety.presets} priority settings`);
process.exit(r.passed ? 0 : 1);
