import { runEval } from "../src/evalset.js";

const r = runEval();
for (const row of r.rows) console.log(`${row.ok ? "ok  " : "FAIL"} ${row.expect.padEnd(8)} ${row.name}`);
console.log(`breaking ${r.breaking.correct}/${r.breaking.total} · safe ${r.safe.correct}/${r.safe.total} · compiler alone would catch ${r.compileOnly.caught}/${r.compileOnly.total}`);
process.exitCode = r.rows.every((x) => x.ok) ? 0 : 1;
