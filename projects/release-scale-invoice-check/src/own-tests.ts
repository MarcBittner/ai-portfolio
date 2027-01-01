/** The change's own tests: 14 checks on 200 time entries at one small firm, with the sums worked out by hand. */
import type { compile } from './apex.js';
import { emptyDb } from './data.js';

// Each entry is 2.0 hours at 300 dollars, every matter has 10 percent off above 10,000 dollars.
const ENTRIES = [60, 45, 30, 25, 18, 12, 7, 3];
const TOTALS = [33_400, 25_300, 17_200, 14_500, 10_720, 7_200, 4_200, 1_800];

export function ownTests(program: ReturnType<typeof compile>): { passed: number; total: number } {
  const db = emptyDb();
  ENTRIES.forEach((n, i) => {
    db.prepare('INSERT INTO matter VALUES (?, 10)').run(i + 1);
    for (let k = 0; k < n; k++) db.prepare('INSERT INTO entry (matter, day, lawyer, hours, rate, billed) VALUES (?, 1, 1, 20, 300, 0)').run(i + 1);
  });
  const run = program.run(db);
  const cents = (pick: 'hours' | 'discount' | 'total', matter: number) =>
    run.invoices.filter((x) => x.matter === matter).reduce((sum, x) => sum + x[pick].n / 10 ** x[pick].s, 0);
  const all = (pick: 'hours' | 'discount') => ENTRIES.reduce((sum, _, i) => sum + cents(pick, i + 1), 0);
  const checks = [
    !run.stop,
    run.invoices.length === ENTRIES.length,
    new Set(run.invoices.map((x) => x.matter)).size === run.invoices.length,
    ...TOTALS.map((total, i) => cents('total', i + 1) === total),
    all('hours') === 400,
    all('discount') === 5_680,
    [6, 7, 8].every((matter) => cents('discount', matter) === 0 && cents('total', matter) > 0),
  ];
  db.close();
  return { passed: checks.filter(Boolean).length, total: checks.length };
}
