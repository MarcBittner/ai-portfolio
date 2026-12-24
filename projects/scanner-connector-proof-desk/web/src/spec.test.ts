import { describe, expect, it } from 'vitest';
import { keyChoices, sameKey, setLevel, toggleKey, verdict, type Proof, type Spec } from './spec';

const spec: Spec = { findings_at: 'x', fields: {}, severity_map: { P1: 'high' }, key: ['rule', 'uid'], coverage: null, missing: 'close', mask_secrets: false, scanned_at: null };
const proof = (replay: Partial<Proof['replay']>, ok = false) => ({ ok, steady: ['rule', 'file'], replay: { duplicates: 0, wrong: 0, held: 0, ...replay } }) as Proof;

describe('verdict', () => {
  it('says what happens to the tickets', () => {
    expect(verdict(proof({ duplicates: 50, wrong: 68, held: 2 }))).toBe('On the second run it would open 50 duplicate tickets, close 68 tickets nobody has shown to be fixed and hold back 2 findings.');
    expect(verdict(proof({ wrong: 1 }))).toBe('On the second run it would close 1 ticket nobody has shown to be fixed.');
  });
  it('does not call a failing check clean', () => expect(verdict(proof({}))).toContain('fails'));
  it('says yes only when all checks pass', () => expect(verdict(proof({}, true))).toContain('only what really changed'));
});

it('edits leave the old spec alone', () => {
  expect(toggleKey(spec, 'uid').key).toEqual(['rule']);
  expect(toggleKey(spec, 'file').key).toEqual(['rule', 'uid', 'file']);
  expect(setLevel(spec, 'P1', '').severity_map).toEqual({});
  expect(setLevel(spec, 'P2', 'low').severity_map).toEqual({ P1: 'high', P2: 'low' });
  expect(spec.key).toEqual(['rule', 'uid']);
});

it('a field that never comes back stays visible while it is in the key', () => {
  expect(keyChoices(proof({}), spec)).toEqual(['file', 'rule', 'uid']);
  expect(sameKey(['a', 'b'], ['b', 'a'])).toBe(true);
  expect(sameKey(['a'], ['a', 'b'])).toBe(false);
});
