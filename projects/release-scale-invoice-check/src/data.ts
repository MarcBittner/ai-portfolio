/** Writes one made-up firm to SQLite from a plan: how many entries wait in each matter, and how many it holds in all. */
import { DatabaseSync } from 'node:sqlite';
import { random } from './random.js';

export interface FirmPlan { name: string; total: number; sizes: number[]; discounts: number[]; seed: number }

const RATES = [220, 280, 350, 420, 520];

export function emptyDb(path = ':memory:'): DatabaseSync {
  const db = new DatabaseSync(path);
  db.exec(`PRAGMA journal_mode = OFF; PRAGMA synchronous = OFF;
    CREATE TABLE matter (id INTEGER PRIMARY KEY, discount INTEGER NOT NULL);
    CREATE TABLE entry (id INTEGER PRIMARY KEY, matter INTEGER NOT NULL, day INTEGER NOT NULL, lawyer INTEGER NOT NULL,
      hours INTEGER NOT NULL, rate INTEGER NOT NULL, billed INTEGER NOT NULL);
    CREATE INDEX entry_waiting ON entry (matter) WHERE billed = 0`);
  return db;
}

export function firmDb(plan: FirmPlan, path = ':memory:'): DatabaseSync {
  const db = emptyDb(path);
  db.exec('BEGIN');
  const next = random(plan.seed);
  const pick = (n: number) => Math.floor(next() * n);
  const matter = db.prepare('INSERT INTO matter VALUES (?, ?)');
  plan.sizes.forEach((_, i) => matter.run(i + 1, plan.discounts[i]));

  // Which matter each row belongs to: above zero waits for an invoice, below zero is history already billed.
  const waiting = plan.sizes.reduce((a, b) => a + b, 0);
  const rows = new Int32Array(Math.max(plan.total, waiting));
  let at = 0;
  plan.sizes.forEach((size, i) => { for (let k = 0; k < size; k++) rows[at++] = i + 1; });
  while (at < rows.length) rows[at++] = -(1 + pick(plan.sizes.length));
  for (let i = rows.length - 1; i > 0; i--) {
    const j = pick(i + 1);
    const swap = rows[i]; rows[i] = rows[j]; rows[j] = swap;
  }
  const entry = db.prepare('INSERT INTO entry (matter, day, lawyer, hours, rate, billed) VALUES (?, ?, ?, ?, ?, ?)');
  for (const m of rows) entry.run(Math.abs(m), pick(365), pick(60), 1 + pick(40), RATES[pick(RATES.length)], m < 0 ? 1 : 0);
  db.exec('COMMIT');
  return db;
}
