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
    expect(record(c, yes)).toContain('Fri 12 Feb 2027: HHS, large breach report, 590 people');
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

it('names what the intruder did outside the mail and does not judge it', () => {
  const x = { ...c, log: [...c.log, { ...c.log.find((e) => e.ip === '192.0.2.140')!, kind: 'other' as const, op: 'FileDownloaded' }].sort((x, y) => x.time - y.time) };
  const f = find(x, { ...NO_ANSWERS, doubt: { kind: 'count', on: first.doubtOn } });
  expect(f.outside).toEqual(['FileDownloaded']);
  expect(record(x, f)).toContain('Not judged here: FileDownloaded');
  expect(first.outside).toEqual([]);
});

it('asks again when only the kinds of data are in doubt', () => {
  const r = openCase({ ...SAMPLE, mail: SAMPLE.mail.replace('H5001..H5224,name; dob; medical', 'H1001,name; ssn').replace('P6001..P6038', '') });
  if (!r.ok) throw new Error(r.errors.join());
  const f = find(r.value, NO_ANSWERS);
  expect(f.unsure).toHaveLength(0);
  expect(f.open).toEqual(['1 person already proven may have lost more kinds of data.']);
  const yes = find(r.value, { ...NO_ANSWERS, doubt: { kind: 'count', on: f.doubtOn } });
  expect(yes.counted.find((p) => p.id === 'H1001')!.data).toContain('ssn');
  expect(record(r.value, yes)).toContain('ssn');
});

it('does not mix your own files with the sample', () => {
  const errs = (o: object) => { const r = openCase({ ...SAMPLE, ...o }); return r.ok ? [] : r.errors; };
  const own = SAMPLE.log.replaceAll('j.alvarado@harborcare.example', 'me@own.example');
  expect(errs({ log: own }).join()).toContain('mail list is still the sample');
  expect(errs({ log: own }).join()).toContain('dates are still those of the sample');
  expect(errs({ mail: SAMPLE.mail.replaceAll('harborcare.example', 'own.example') }).join()).toContain('audit log is still the sample');
  expect(errs({ mail: SAMPLE.mail.replace('H1180', 'H1190') })).toEqual([]);
});

it('refuses a discovery before the phishing mail', () => {
  const r = openCase({ ...SAMPLE, discovered: '2026-12-01T09:00' });
  expect(!r.ok && r.errors[0]).toContain('before the phishing mail');
});
