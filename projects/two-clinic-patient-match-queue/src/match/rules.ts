import type { PatientRecord } from './types.js';

export type Verdict = 'same' | 'not_same' | 'ask';
export type LoosenId = 'name-dob-street' | 'ignore-first-name' | 'dob-one-day';
export type Mark = 'same' | 'different' | 'missing';

export interface Field { label: string; a: string; b: string; mark: Mark }
export interface Rule { id: string; text: string }
export interface Comparison { verdict: Verdict; rule: Rule; fields: Field[] }

export const LOOSENINGS: { id: LoosenId; label: string }[] = [
  { id: 'name-dob-street', label: 'Name, birth date and street are enough' },
  { id: 'ignore-first-name', label: 'Ignore the first name when last name, birth date and phone agree' },
  { id: 'dob-one-day', label: 'Let birth dates be one day apart' },
];

const norm = (s?: string) => (s ?? '').normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^a-z0-9]/g, '');
const both = (x?: string, y?: string) => norm(x) !== '' && norm(x) === norm(y);
const daysApart = (x: string, y: string) => Math.abs(Date.parse(x) - Date.parse(y)) / 86_400_000;

const FIELDS: [string, keyof PatientRecord][] = [
  ['First name', 'given'], ['Middle name', 'middle'], ['Last name', 'family'], ['Born', 'born'],
  ['Phone', 'phone'], ['Street', 'street'], ['Insurance no.', 'member'],
];

function fieldsOf(a: PatientRecord, b: PatientRecord): Field[] {
  return FIELDS.map(([label, key]) => {
    const x = a[key] ?? '';
    const y = b[key] ?? '';
    const mark: Mark = !x || !y ? 'missing' : norm(x) === norm(y) ? 'same' : 'different';
    return { label, a: x, b: y, mark };
  });
}

export function compare(a: PatientRecord, b: PatientRecord, loosen?: LoosenId): Comparison {
  const fields = fieldsOf(a, b);
  const result = (verdict: Verdict, id: string, text: string): Comparison => ({ verdict, rule: { id, text }, fields });

  const sameGiven = both(a.given, b.given);
  const sameFamily = both(a.family, b.family);
  const dayOff = loosen === 'dob-one-day' && a.born !== b.born && daysApart(a.born, b.born) <= 1;
  const skipGiven = loosen === 'ignore-first-name' && sameFamily && both(a.phone, b.phone);

  if (a.born !== b.born && !dayOff) return result('not_same', 'birth-date', 'Birth dates differ, so these are two people.');
  if (!sameGiven && !skipGiven) return result('not_same', 'first-name', 'First names differ. Twins share a birth date and a home, so this keeps them apart.');
  const [m, n] = [norm(a.middle), norm(b.middle)];
  if (m && n && m[0] !== n[0]) return result('not_same', 'middle-name', 'Middle initials differ, so these are two people.');
  if (sameGiven && a.born === b.born && both(a.member, b.member)) {
    return result('same', 'member-number', 'Same insurance member number, birth date and first name: one person, even if the last name changed.');
  }
  if (sameFamily) {
    if (dayOff) return result('same', 'loose-birth-date', 'Loosened: same name, birth dates one day apart.');
    if (skipGiven && !sameGiven) return result('same', 'loose-first-name', 'Loosened: same last name, birth date and phone.');
    if (loosen === 'name-dob-street' && both(a.street, b.street)) return result('same', 'loose-street', 'Loosened: same name, birth date and street.');
    return result('ask', 'name-and-birth-date', 'Same name and birth date, but no shared insurance number. Twins can look like this, so a person decides.');
  }
  if (both(a.phone, b.phone) || both(a.street, b.street)) {
    return result('ask', 'last-name-changed', 'Last name differs, no shared insurance number, same phone or street. It may have changed, so a person decides.');
  }
  return result('not_same', 'no-match', 'Too little agrees to call this one person.');
}

export interface Candidate { record: PatientRecord; person: number | null }

export type Decision =
  | { action: 'link'; person: number; rule: Rule; against: PatientRecord }
  | { action: 'ask'; rule: Rule; against: PatientRecord }
  | { action: 'new' };

/** Where a newly arrived record goes, given the records already filed. */
export function decide(record: PatientRecord, others: Candidate[]): Decision {
  // One clinic with two record numbers means two people, so those charts are out.
  const taken = new Set(others.filter((o) => o.record.source === record.source).map((o) => o.person));
  const hits = others
    .filter((o): o is Candidate & { person: number } => o.person !== null && !taken.has(o.person))
    .map((o) => ({ ...o, cmp: compare(o.record, record) }))
    .filter((o) => o.cmp.verdict !== 'not_same');
  if (hits.length === 0) return { action: 'new' };
  const sure = hits.filter((h) => h.cmp.verdict === 'same');
  if (new Set(sure.map((h) => h.person)).size === 1) {
    return { action: 'link', person: sure[0].person, rule: sure[0].cmp.rule, against: sure[0].record };
  }
  const first = sure[0] ?? hits[0];
  const rule = sure.length > 1 ? { id: 'fits-two', text: 'These details fit two charts, so a person decides.' } : first.cmp.rule;
  return { action: 'ask', rule, against: first.record };
}

/** Pairs a loosened rule would merge that the written rules do not. */
export function wouldMerge(filed: Candidate[], loosen: LoosenId): [Candidate, Candidate][] {
  const out: [Candidate, Candidate][] = [];
  for (let i = 0; i < filed.length; i++) {
    for (let j = i + 1; j < filed.length; j++) {
      const [x, y] = [filed[i], filed[j]];
      if (x.record.source === y.record.source) continue;
      if (x.person !== null && x.person === y.person) continue;
      if (compare(x.record, y.record).verdict === 'same') continue;
      if (compare(x.record, y.record, loosen).verdict === 'same') out.push([x, y]);
    }
  }
  return out;
}
