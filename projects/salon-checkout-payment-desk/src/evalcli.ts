import { runEval } from "./assistant.js";

const r = runEval();
for (const row of r.rows) console.log(`${row.pass ? "PASS" : "FAIL"}  ${row.group.padEnd(8)} ${row.name} ${row.reasons.join("; ")}`);
console.log(`${r.pass}/${r.total}`, JSON.stringify(r.byGroup));
process.exit(r.pass === r.total ? 0 : 1);
