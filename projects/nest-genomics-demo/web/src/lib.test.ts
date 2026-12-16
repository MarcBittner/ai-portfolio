import { describe, expect, it } from 'vitest';
import { armNote, clampPage, clock, consentNeededFirst, money, newKey, pageCount, pageOf, rangeLabel, sigLine, stateIndex } from './lib';

describe('lib', () => {
  it('orders the state machine', () => {
    expect(stateIndex('draft')).toBe(0);
    expect(stateIndex('resulted')).toBe(4);
    expect(stateIndex('nope')).toBe(-1);
  });
  it('formats money and time', () => {
    expect(money(24900)).toBe('$249.00');
    expect(clock('2026-12-15T09:30:12.000Z')).toBe('2026-12-15 09:30');
  });
  it('makes distinct idempotency keys and a webhook snippet', () => {
    expect(newKey()).not.toBe(newKey());
    expect(sigLine('QF')).toContain('x-lab-code: QF');
  });  it('pages a list so no row is ever cut by a scroll box', () => {
    const rows = Array.from({ length: 40 }, (_, i) => i);
    expect(pageCount(40, 8)).toBe(5);
    expect(pageOf(rows, 0, 8)).toEqual([0, 1, 2, 3, 4, 5, 6, 7]);
    expect(pageOf(rows, 4, 8)).toHaveLength(8);
    expect(pageOf(rows, 99, 8)[0]).toBe(32);
    expect(clampPage(-3, 40, 8)).toBe(0);
    expect(rangeLabel(1, 40, 8)).toBe('9-16 of 40');
    expect(rangeLabel(0, 0, 8)).toBe('0 of 0');
    expect(pageOf([], 0, 8)).toEqual([]);
  });
  it('lists patients that still need consent first, keeping id order inside each group', () => {
    const ps = [
      { id: 'P-1', consentedAt: 'x' },
      { id: 'P-2', consentedAt: null },
      { id: 'P-3', consentedAt: 'x' },
      { id: 'P-4', consentedAt: null },
    ];
    expect(consentNeededFirst(ps).map((p) => p.id)).toEqual(['P-2', 'P-4', 'P-1', 'P-3']);
  });
  it('words the arm-a-failure note', () => {
    expect(armNote(1)).toBe('The lab API will time out on its next 1 call. Now place an order.');
    expect(armNote(3)).toContain('3 calls');
  });
});
