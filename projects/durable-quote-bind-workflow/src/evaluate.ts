import type { PGlite } from "@electric-sql/pglite";
import { openDb } from "./db.ts";
import { runOn, SCENARIOS } from "./scenarios.ts";

export async function evaluate(db: PGlite) {
  const rows = [];
  for (const s of SCENARIOS) {
    const legacy = await runOn(db, "legacy", s);
    const durable = await runOn(db, "durable", s);
    rows.push({
      id: s.id,
      title: s.title,
      legacy: legacy.pass ? "correct" : legacy.problems.join("; "),
      durable: durable.pass ? "correct" : durable.problems.join("; "),
      pass: durable.pass,
    });
  }
  return { passed: rows.filter((r) => r.pass).length, total: rows.length, rows };
}

if (process.argv[1]?.endsWith("evaluate.ts")) {
  const report = await evaluate(await openDb());
  console.table(report.rows);
  console.log(`${report.passed}/${report.total} scenarios correct on the durable workflow`);
  process.exit(report.passed === report.total ? 0 : 1);
}
