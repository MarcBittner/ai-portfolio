/**
 * Judges the 60 changes three times: by their own tests, by this check on the stand-ins, and on the full firms
 * (the truth). Writes the five counts per firm and the result to data/. Takes a few minutes.
 */
import { writeFileSync } from 'node:fs';
import { compile } from './apex.js';
import { changes } from './changes.js';
import { judgeFirm } from './check.js';
import { firmDb } from './data.js';
import { NAMES, SEED, countsOf, fullFirm, standIn } from './firms.js';
import { ownTests } from './own-tests.js';

const full = NAMES.map((_, i) => fullFirm(i));
const counts = full.map(countsOf);
writeFileSync(new URL('../data/firm-counts.json', import.meta.url), `${JSON.stringify({ seed: SEED, firms: counts }, null, 1)}\n`);
const truthDbs = full.map((plan) => firmDb(plan));
const standInDbs = counts.map((c, i) => firmDb(standIn(c, i)));

const firstFailure = (program: ReturnType<typeof compile>, dbs: typeof truthDbs) => {
  for (const [i, db] of dbs.entries()) {
    const v = judgeFirm(program, db);
    if (v.status === 'unknown') throw new Error(v.reason);
    if (v.status !== 'right') return { firm: NAMES[i], status: v.status };
  }
  return null;
};

const rows = changes().map((change) => {
  const program = compile(change.source);
  const own = ownTests(program);
  const row = { id: change.id, kind: change.kind, number: change.number, built: change.faulty, ownPass: own.passed === own.total, check: firstFailure(program, standInDbs), truth: firstFailure(program, truthDbs) };
  console.log(row.id, row.kind, row.number, '| own', row.ownPass ? 'pass' : 'FAIL', '| check', row.check?.firm ?? 'ship', '| truth', row.truth?.firm ?? 'ship');
  return row;
});
const faulty = rows.filter((r) => r.truth), good = rows.filter((r) => !r.truth);
const result = {
  seed: SEED,
  ranOn: new Date().toISOString().slice(0, 10),
  cases: rows.length,
  faulty: faulty.length,
  good: good.length,
  ownTests: { letThrough: faulty.filter((r) => r.ownPass).length, heldUp: good.filter((r) => !r.ownPass).length },
  check: { letThrough: faulty.filter((r) => !r.check).length, heldUp: good.filter((r) => r.check).length },
  misses: rows.filter((r) => !r.check !== !r.truth).map((r) => ({ kind: r.kind, number: r.number, check: r.check, truth: r.truth })),
};
writeFileSync(new URL('../data/count-result.json', import.meta.url), `${JSON.stringify(result, null, 1)}\n`);
console.log(JSON.stringify(result));
