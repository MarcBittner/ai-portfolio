import type { PGlite } from "@electric-sql/pglite";
import { openDb, reset } from "./db.ts";
import { Engine, type PaymentEvent } from "./engine.ts";
import { runScenario, SAMPLE, SCENARIOS } from "./scenarios.ts";

// Small seeded generator so a failing run can be replayed exactly.
function random(seed: number) {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Pays (and sometimes refunds), then delivers the events duplicated, re-numbered and shuffled. */
export async function randomRun(db: PGlite, seed: number, safe = true): Promise<boolean> {
  const next = random(seed);
  await reset(db, "evals");
  const e = new Engine(db, "evals", safe);
  await e.addInstallment(SAMPLE);
  const paid = await e.charge(SAMPLE.id, SAMPLE.amount_cents);
  if (next() < 0.5) await e.charge(SAMPLE.id, SAMPLE.amount_cents);
  const events: PaymentEvent[] = [paid];
  const refunded = next() < 0.4;
  if (refunded) events.push(await e.refund(paid));
  const deliveries = events.flatMap((evt) =>
    Array.from({ length: 1 + Math.floor(next() * 3) }, (_, i) => (next() < 0.3 ? { ...evt, id: `${evt.id}_${i}` } : evt)),
  );
  for (let i = deliveries.length - 1; i > 0; i--) {
    const j = Math.floor(next() * (i + 1));
    [deliveries[i], deliveries[j]] = [deliveries[j], deliveries[i]];
  }
  for (const d of deliveries) await e.deliver(d);
  const a = await e.account(SAMPLE.id);
  return a.charges === 1 && a.posted_cents === (refunded ? 0 : SAMPLE.amount_cents) && a.status === (refunded ? "refunded" : "paid");
}

export async function evaluate(db: PGlite, runs = 40) {
  const rows = [];
  for (const s of SCENARIOS) {
    const on = (await runScenario(db, s.id, true, "evals"))!.result;
    const off = (await runScenario(db, s.id, false, "evals"))!.result;
    rows.push({ title: s.title, protected: on.correct, unprotected: off.correct });
  }
  let balanced = 0;
  for (let seed = 1; seed <= runs; seed++) if (await randomRun(db, seed)) balanced++;
  return { rows, passed: rows.filter((r) => r.protected).length, total: rows.length, random: { runs, balanced } };
}

if (process.argv[1]?.endsWith("evaluate.ts")) {
  const report = await evaluate(await openDb(), 200);
  console.log(JSON.stringify(report, null, 2));
  process.exit(report.passed === report.total && report.random.balanced === report.random.runs ? 0 : 1);
}
