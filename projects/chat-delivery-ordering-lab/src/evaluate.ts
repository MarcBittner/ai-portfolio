import type { PGlite } from "@electric-sql/pglite";
import { ALL_OFF, ALL_ON } from "./chat.ts";
import { openDb } from "./db.ts";
import { random, simulate, type Faults } from "./sim.ts";

export type Report = { runs: number; rows: { id: string; label: string; unguardedFailures: number; guardedFailures: number }[]; passed: boolean };

export async function evaluate(db: PGlite, runs = 60): Promise<Report> {
  const rows = new Map<string, Report["rows"][number]>();
  for (let seed = 100; seed < 100 + runs; seed++) {
    const r = random(seed * 31);
    const faults: Faults = { lostAck: r() < 0.5, reorder: r() < 0.5, offline: r() < 0.5, skewedClock: r() < 0.5, staleReceipt: r() < 0.5 };
    for (const guarded of [false, true]) {
      const run = await simulate(db, guarded ? ALL_ON : ALL_OFF, faults, seed);
      for (const c of run.checks) {
        const row = rows.get(c.id) ?? { id: c.id, label: c.label, unguardedFailures: 0, guardedFailures: 0 };
        if (!c.ok) row[guarded ? "guardedFailures" : "unguardedFailures"]++;
        rows.set(c.id, row);
      }
    }
  }
  const list = [...rows.values()];
  // An invariant that never fails without the guard would prove nothing, so that fails the gate too.
  return { runs, rows: list, passed: list.every((x) => x.guardedFailures === 0 && x.unguardedFailures > 0) };
}

if (process.argv[1]?.endsWith("evaluate.ts")) {
  const report = await evaluate(await openDb(), 200);
  console.table(report.rows);
  console.log(report.passed ? "PASS" : "FAIL");
  process.exit(report.passed ? 0 : 1);
}
