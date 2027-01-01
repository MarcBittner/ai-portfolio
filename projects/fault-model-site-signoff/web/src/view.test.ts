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
  const misses = site('Harrow Point', 'hold', 'misses');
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
    expect(guide(result('lots', 'rc3', [misses]), 'Harrow Point')?.action).toBeNull();
    expect(guide(result('lots', 'rc3', [site('Harrow Point', 'beside', 'level')]))).toBeNull();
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
    expect(parseTrace('1, 2', 3)).toBe('2 places found, 3 needed. Leave a place empty for a missing sample.');
  });
});
