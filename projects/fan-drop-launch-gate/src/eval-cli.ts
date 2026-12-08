import { runEval } from "./eval";

const r = runEval();
for (const row of r.rows) console.log(`${row.ok ? "PASS" : "FAIL"}  ${row.kind.padEnd(9)} ${row.id.padEnd(34)} ${row.detail}`);
console.log(`\n${r.passed}/${r.total} passed  (${Object.entries(r.byKind).map(([k, v]) => `${k} ${v}`).join(", ")})`);
process.exit(r.passed === r.total ? 0 : 1);
