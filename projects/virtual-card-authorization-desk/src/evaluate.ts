import { runScenario, SCENARIOS } from "./scenarios.ts";

export async function evaluate() {
  const rows = [];
  for (const s of SCENARIOS) {
    const on = (await runScenario(s.id, true))!;
    const off = (await runScenario(s.id, false))!;
    rows.push({ id: s.id, title: s.title, expectCents: s.expectCents, on: on.chargedCents, onCorrect: on.correct, off: off.chargedCents, offCorrect: off.correct });
  }
  return { rows, onPassed: rows.filter((r) => r.onCorrect).length, offPassed: rows.filter((r) => r.offCorrect).length, total: rows.length };
}

if (process.argv[1]?.endsWith("evaluate.ts")) {
  const report = await evaluate();
  console.table(report.rows);
  console.log(`protections on: ${report.onPassed}/${report.total} correct · off: ${report.offPassed}/${report.total}`);
  if (report.onPassed !== report.total) process.exit(1);
}
