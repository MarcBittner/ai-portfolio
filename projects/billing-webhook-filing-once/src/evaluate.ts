import type { PGlite } from "@electric-sql/pglite";
import { openDb } from "./db.ts";
import { runScenario, SCENARIOS } from "./scenarios.ts";

export async function evaluate(db: PGlite) {
  const rows = [];
  for (const s of SCENARIOS) {
    const on = (await runScenario(db, s.id, true))!.result;
    const off = (await runScenario(db, s.id, false))!.result;
    rows.push({ id: s.id, title: s.title, expected: s.expected, protected: on.returns, unprotected: off.returns, pass: on.correct });
  }
  return { passed: rows.filter((r) => r.pass).length, total: rows.length, rows };
}

if (process.argv[1]?.endsWith("evaluate.ts")) {
  const report = await evaluate(await openDb());
  console.table(report.rows);
  console.log(`${report.passed}/${report.total} scenarios filed the expected number of returns`);
  process.exit(report.passed === report.total ? 0 : 1);
}
