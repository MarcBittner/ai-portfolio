/**
 * What each invoice should be, worked out a second way: one SQL sum per matter and whole-number money.
 * It shares no code with the interpreter or the classes under test.
 */
import type { DatabaseSync } from 'node:sqlite';

export interface Sum { tenths: number; tenthDollars: number }
export interface Right { tenths: number; discount: number; total: number }

/** Money in cents. The percent comes off what is above 10,000 dollars, half a cent rounding up. */
export function invoiceFor(sum: Sum, percent: number): Right {
  const cents = sum.tenthDollars * 10;
  const discount = Math.floor((Math.max(cents - 1_000_000, 0) * percent + 50) / 100);
  return { tenths: sum.tenths, discount, total: cents - discount };
}

export function rightInvoices(db: DatabaseSync): Map<number, Right> {
  const rows = db.prepare(
    `SELECT e.matter AS matter, SUM(e.hours) AS tenths, SUM(e.hours * e.rate) AS tenthDollars, m.discount AS percent
     FROM entry e JOIN matter m ON m.id = e.matter WHERE e.billed = 0 GROUP BY e.matter`,
  ).iterate();
  const out = new Map<number, Right>();
  for (const r of rows) out.set(r.matter as number, invoiceFor({ tenths: r.tenths as number, tenthDollars: r.tenthDollars as number }, r.percent as number));
  return out;
}
