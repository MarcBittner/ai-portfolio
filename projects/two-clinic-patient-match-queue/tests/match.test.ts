import { describe, expect, it } from 'vitest';
import { compare, decide, wouldMerge } from '../src/match/rules.js';
import type { PatientRecord } from '../src/match/types.js';

const a = (over: Partial<PatientRecord> = {}): PatientRecord => ({
  source: 'northside', localId: 'N1', given: 'Maria', family: 'Santos', born: '1993-02-17',
  phone: '555-0140', street: '14 Alder Way', member: 'M100', ...over,
});
const b = (over: Partial<PatientRecord> = {}): PatientRecord => a({ source: 'riverbend', localId: 'R1', ...over });
const held = (record: PatientRecord, person: number) => ({ record, person });

describe('compare', () => {
  it('different birth dates are not the same person', () => {
    const r = compare(a(), b({ born: '1993-02-18' }));
    expect([r.verdict, r.rule.id]).toEqual(['not_same', 'birth-date']);
  });
  it('different first names are not the same, even with a shared home and phone (twins)', () => {
    const r = compare(a({ given: 'Ines', member: 'M1' }), b({ given: 'Iris', member: 'M2' }));
    expect([r.verdict, r.rule.id]).toEqual(['not_same', 'first-name']);
  });
  it('different middle initials are not the same', () => {
    expect(compare(a({ middle: 'Elena' }), b({ middle: 'I' })).rule.id).toBe('middle-name');
    expect(compare(a({ middle: 'Elena' }), b({ middle: 'E' })).verdict).toBe('same');
  });
  it('same member number, birth date and first name are one person, changed last name included', () => {
    const r = compare(a({ given: 'Priya', family: 'Raman' }), b({ given: 'priya ', family: 'Shah' }));
    expect([r.verdict, r.rule.id]).toEqual(['same', 'member-number']);
  });
  it('name and birth date without a shared member number are never merged on their own', () => {
    const r = compare(a(), b({ member: undefined, phone: '555-0199' }));
    expect([r.verdict, r.rule.id]).toEqual(['ask', 'name-and-birth-date']);
  });
  it('even a full agreement of name, birth date, phone and street asks without the member number', () => {
    expect(compare(a(), b({ member: undefined })).verdict).toBe('ask');
    expect(compare(a(), b({ member: 'M200' })).verdict).toBe('ask');
  });
  it('a changed last name with no member number asks', () => {
    const r = compare(a(), b({ family: 'Reyes', member: undefined }));
    expect([r.verdict, r.rule.id]).toEqual(['ask', 'last-name-changed']);
  });
  it('nothing much in common is not the same', () => {
    const r = compare(a(), b({ family: 'Reyes', member: undefined, phone: '555-0111', street: '2 Elm Road' }));
    expect(r.verdict).toBe('not_same');
  });
  it('marks every field same, different or missing', () => {
    const marks = Object.fromEntries(compare(a(), b({ phone: '555-0199', member: undefined })).fields.map((f) => [f.label, f.mark]));
    expect(marks).toMatchObject({ 'First name': 'same', 'Born': 'same', 'Phone': 'different', 'Insurance no.': 'missing', 'Street': 'same' });
  });
});

describe('decide', () => {
  it('links on a sure match', () => {
    expect(decide(b(), [held(a(), 7)])).toMatchObject({ action: 'link', person: 7 });
  });
  it('starts a new chart when nothing matches', () => {
    expect(decide(b({ born: '1980-01-01' }), [held(a(), 7)])).toMatchObject({ action: 'new' });
  });
  it('asks when the details fit two people', () => {
    const r = decide(b(), [held(a(), 7), held(a({ source: 'other', localId: 'O1' }), 8)]);
    expect(r.action).toBe('ask');
  });
  it('never links two record numbers of one clinic', () => {
    expect(decide(a({ localId: 'N2' }), [held(a(), 7)])).toMatchObject({ action: 'new' });
  });
});

describe('loosened rules', () => {
  const twins = [held(a({ member: 'M1' }), 1), held(b({ member: undefined, phone: '555-0177' }), 2)];
  it('name, birth date and street as enough would merge the two Marias', () => {
    expect(wouldMerge(twins, 'name-dob-street')).toHaveLength(1);
  });
  it('ignoring the first name would merge twins who share a phone', () => {
    const t = [held(a({ given: 'Ines', member: 'M1' }), 1), held(b({ given: 'Iris', member: 'M2' }), 2)];
    expect(wouldMerge(t, 'ignore-first-name')).toHaveLength(1);
    expect(wouldMerge(t, 'name-dob-street')).toHaveLength(0);
  });
  it('allowing birth dates one day apart merges two different women', () => {
    const t = [held(a({ given: 'Nina', born: '1991-04-12', member: 'M1' }), 1), held(b({ given: 'Nina', born: '1991-04-13', member: 'M2', phone: '1', street: 'x' }), 2)];
    expect(wouldMerge(t, 'dob-one-day')).toHaveLength(1);
  });
  it('proposes nothing that the strict rules already merged', () => {
    expect(wouldMerge([held(a(), 1), held(b(), 1)], 'name-dob-street')).toHaveLength(0);
  });
});
