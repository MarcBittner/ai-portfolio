import { describe, expect, it } from 'vitest';
import { find, NO_ANSWERS, openCase, peopleCsv, record, SAMPLE, type Answers } from './caseFile';

const c = (() => { const r = openCase(SAMPLE, true); if (!r.ok) throw new Error(r.errors.join()); return r.value; })();
const first = find(c, NO_ANSWERS);

describe('the record', () => {
  it('is held back until the doubtful mail has an answer', () => {
    expect(first.open).toEqual(['262 people are neither proven nor ruled out.']);
    expect(record(c, first)).toBeNull();
  });
  it('counts them, or sets them aside with all four factors', () => {
    const yes = find(c, { ...NO_ANSWERS, doubt: { kind: 'count', on: first.doubtOn } });
    expect(yes.counted).toHaveLength(693); // 431 + 262
    expect(record(c, yes)).toContain('Fri 12 Feb 2027: HHS, now, 590 people');
    const no = find(c, { ...NO_ANSWERS, doubt: { kind: 'low', who: 'Known partner', done: 'Sworn deletion', on: first.doubtOn } });
    const text = record(c, no)!;
    for (const x of ['1. Data involved: ', '2. Who had access: Known partner', '3. Whether', '4. What reduced the risk: Sworn deletion', 'Mon 1 Mar 2027: HHS, yearly report, 366 people']) expect(text).toContain(x);
  });
  it('names the locked file it left out', () => {
    const yes = find(c, { ...NO_ANSWERS, doubt: { kind: 'count', on: first.doubtOn } });
    expect(record(c, yes)).toContain('"Chart audit sample (locked file)", 60 people');
  });
});

it('an answer about the doubtful mail falls away when the sessions change', () => {
  const a: Answers = { ...NO_ANSWERS, doubt: { kind: 'count', on: first.doubtOn } };
  const stolen = first.groups.find((g) => g.ip === '192.0.2.155')!;
  const changed = find(c, { ...a, marks: { [stolen.key]: 'user' } });
  expect(changed.doubt).toBeNull();
  expect(changed.proven).toHaveLength(220); // 155 + 65
  expect(changed.open).toHaveLength(1);
  expect(find(c, { ...a, marks: { [stolen.key]: 'attacker' } }).open).toEqual([]);
});

it('no intruder means no record, not an all-clear', () => {
  const marks = Object.fromEntries(first.groups.map((g) => [g.key, 'user' as const]));
  const f = find(c, { ...NO_ANSWERS, marks });
  expect(f.counted).toHaveLength(0);
  expect(record(c, f)).toBeNull();
});

it('opened mail that is missing from the list holds the record back', () => {
  const r = openCase({ ...SAMPLE, mail: SAMPLE.mail.split('\n').filter((l) => !l.includes('visit-2')).join('\n') });
  if (!r.ok) throw new Error();
  const f = find(r.value, NO_ANSWERS);
  expect(f.open).toHaveLength(2);
  const a = { ...NO_ANSWERS, doubt: { kind: 'count' as const, on: f.doubtOn }, missing: { note: 'Restored from backup, no patient data', on: f.missingOn } };
  expect(record(r.value, find(r.value, a))).toContain('Opened mail missing from the list (1): Restored');
});

it('the list has one line per person and cannot start a formula', () => {
  const csv = peopleCsv([...first.proven, { id: '=1+1', heldFor: '', level: 'proven', why: '', subject: '', data: [] }]);
  expect(csv.trim().split('\n')).toHaveLength(1 + 431 + 1);
  expect(csv).toContain("'=1+1");
});

it('a case with faults is refused with all of them', () => {
  const r = openCase({ log: '', mail: '', contracts: 'x', since: '', discovered: '' });
  expect(!r.ok && r.errors).toHaveLength(5);
});
