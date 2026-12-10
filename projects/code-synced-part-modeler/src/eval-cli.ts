import { evaluate } from "./evals";

const report = evaluate();
for (const c of report.classes) console.log(`${c.name.padEnd(8)} ${c.passed}/${c.total}`);
for (const r of report.rows.filter((r) => !r.pass)) console.log(`FAIL ${r.request} -> ${r.got}`);
process.exit(report.ok ? 0 : 1);
