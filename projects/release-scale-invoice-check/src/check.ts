/** Runs one class at one firm and compares every invoice with the plain calculation. */
import type { DatabaseSync } from 'node:sqlite';
import { compile, type Stop } from './apex.js';
import { setScale, type Dec } from './dec.js';
import { CannotCheck } from './errors.js';
import { rightInvoices, type Right } from './plain.js';

export interface Wrong { matter: number; billed: Right[]; right: Right | null; cents: number }
export interface Verdict {
  status: 'right' | 'wrong' | 'stopped' | 'unknown';
  read: number; largest: number; portions: number; invoices: number;
  stop?: Stop; wrong: Wrong[]; cents: number; reason?: string;
}

/** A value of the class as whole cents or tenths; a value with more places than that cannot be equal. */
const whole = (v: Dec, places: number) => {
  const cut = setScale(v, places, 'DOWN');
  return v.s <= places || v.n === cut.n * 10 ** (v.s - places) ? cut.n : NaN;
};

export function judgeFirm(source: string | ReturnType<typeof compile>, db: DatabaseSync): Verdict {
  const empty = { read: 0, largest: 0, portions: 0, invoices: 0, wrong: [], cents: 0 };
  try {
    const run = (typeof source === 'string' ? compile(source) : source).run(db);
    const base = { read: run.entriesRead, largest: run.largest, portions: run.portions, invoices: run.invoices.length };
    if (run.stop) return { ...base, status: 'stopped', stop: run.stop, wrong: [], cents: 0 };
    const billed = new Map<number, Right[]>();
    for (const i of run.invoices) {
      let all = billed.get(i.matter);
      if (!all) billed.set(i.matter, (all = []));
      all.push({ tenths: whole(i.hours, 1), discount: whole(i.discount, 2), total: whole(i.total, 2) });
    }
    const right = rightInvoices(db);
    const wrong: Wrong[] = [];
    for (const matter of new Set([...right.keys(), ...billed.keys()])) {
      const want = right.get(matter) ?? null;
      const got = billed.get(matter) ?? [];
      const [one] = got;
      if (want && got.length === 1 && one.tenths === want.tenths && one.discount === want.discount && one.total === want.total) continue;
      wrong.push({ matter, billed: got, right: want, cents: Math.abs(got.reduce((sum, g) => sum + g.total, 0) - (want?.total ?? 0)) });
    }
    wrong.sort((a, b) => b.cents - a.cents || a.matter - b.matter);
    return { ...base, status: wrong.length ? 'wrong' : 'right', wrong, cents: wrong.reduce((sum, w) => sum + w.cents, 0) };
  } catch (e) {
    if (!(e instanceof CannotCheck)) throw e;
    return { ...empty, status: 'unknown', reason: e.message };
  }
}
