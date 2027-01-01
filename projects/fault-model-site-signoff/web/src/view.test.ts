import { describe, expect, it } from 'vitest';
import type { Result, Site } from './api';
import { fromHash, guide, headline, money, parseTrace, toHash } from './view';

const site = (name: string, verdict: Site['verdict'], blocked_by: string | null, level = 0.5) =>
  ({ site: name, verdict, blocked_by, disagree_pct: 24.6, setting: { level } }) as Site;
const result = (split: 'wafers' | 'lots', build: 'rc1' | 'rc2' | 'rc3', sites: Site[]) =>
  ({ sites, release_level: 0.5, sample: { split, build, test: { pct: 77 }, claim: { pct: 91 } } }) as Result;

describe('place in the address', () => {
  it('survives a round trip, also with a space in the name', () => {
    const place = { site: 'Harrow Point', split: 'lots', build: 'rc2' } as const;
    expect(fromHash(toHash(place))).toEqual(place);
  });
  it('falls back to the start on nonsense', () => {
    expect(fromHash('#split=x&build=%')).toEqual({ site: null, split: 'wafers', build: 'rc1' });
  });
});

describe('guide', () => {
  const held = site('Lindmoor', 'hold', 'same_answer');
  const misses = { ...site('Harrow Point', 'hold', 'misses'), limits: { missed: 18, cost_week: 1633 }, curve: [
    { level: 0.05, missed: 2, cost_week: 2060 }, { level: 0.2, missed: 8, cost_week: 778 },
    { level: 0.4, missed: 18, cost_week: 930 }, { level: 0.5, missed: 22, cost_week: 700 },
  ] } as Site;
  it('starts with the training', () => {
    expect(guide(result('wafers', 'rc1', [held]))?.action).toEqual({ split: 'lots' });
  });
  it('then opens the site where the product differs, then loads the next build', () => {
    expect(guide(result('lots', 'rc1', [misses, held]))?.action).toEqual({ site: 'Lindmoor' });
    expect(guide(result('lots', 'rc1', [misses, held]), 'Lindmoor')?.action).toEqual({ build: 'rc2' });
    expect(guide(result('lots', 'rc2', [misses, held]), 'Lindmoor')?.action).toEqual({ build: 'rc3' });
  });
  it('then goes to the site that lets too many through, and ends when nothing is held', () => {
    expect(guide(result('lots', 'rc3', [misses]))?.action).toEqual({ site: 'Harrow Point' });
    expect(guide(result('lots', 'rc3', [misses]), 'Harrow Point')?.action).toEqual({ level: 0.2 });
    expect(guide(result('lots', 'rc3', [site('Harrow Point', 'beside', 'level')]))?.text).toContain('Harrow Point');
    expect(guide(result('lots', 'rc3', [site('Northfield', 'go_live', null)]))).toBeNull();
  });
  it('says what is wrong at the held site, and never that a cheaper model is no better', () => {
    expect(guide(result('lots', 'rc3', [misses]))?.text).toBe('At Harrow Point the model lets more faulty wafers through than today\'s limits.');
    expect(guide(result('lots', 'rc3', [{ ...misses, blocked_by: 'cost' }]))?.text).toBe('At Harrow Point the model costs more than today\'s limits.');
  });
  it('offers only a level that is cheaper than the limits and lets no more wafers through', () => {
    const none = { ...misses, curve: [{ level: 0.5, missed: 22, cost_week: 700 }, { level: 0.1, missed: 2, cost_week: 1633 }] } as Site;
    expect(guide(result('lots', 'rc3', [none]), 'Harrow Point')).toEqual({ text: 'No alarm level beats today\'s limits here. The model needs more training.', label: '', action: null });
  });
  it('has nothing to say about a visitor\'s own wafers', () => {
    expect(guide({ ...result('lots', 'rc1', [held]), sample: null })).toBeNull();
  });
});

describe('words and numbers', () => {
  it('counts the sites that may go live', () => {
    const a = site('A', 'go_live', null), b = site('B', 'hold', 'cost');
    expect(headline([b])).toBe('The site may not go live yet.');
    expect(headline([b, b])).toBe('No site may go live yet.');
    expect(headline([a, b])).toBe('1 of 2 sites may go live.');
    expect(headline([a, a])).toBe('All 2 sites may go live.');
  });
  it('writes money with its sign in front', () => {
    expect(money(5940)).toBe('$5,940');
    expect(money(-78)).toBe('−$78');
    expect(money(null)).toBe('not known');
  });
  it('reads a pasted trace and names what it cannot read', () => {
    expect(parseTrace('1, 2.5,,4', 4)).toEqual([1, 2.5, null, 4]);
    expect(parseTrace('1\t\t3', 3)).toEqual([1, null, 3]);
    expect(parseTrace('1, x', 2)).toBe('"x" is not a number.');
    expect(parseTrace('1, 1e300', 2)).toBe('"1e300" is out of range. Use a number from -100,000 to 100,000.');
    expect(parseTrace('1, 2', 3)).toBe('2 places found, 3 needed. Leave a place empty for a missing sample.');
  });
});
