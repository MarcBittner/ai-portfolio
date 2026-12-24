import { describe, expect, it } from 'vitest';
import { roomFrom } from './client';
import { parse } from './route';
import { colleagueValue, threeMonthsEarlier } from './text';
import type { Answer } from './text';

it('works out the date the form opens with', () => {
  expect(threeMonthsEarlier('2028-01-01')).toBe('2027-10-01');
  expect(threeMonthsEarlier('2028-05-31')).toBe('2028-02-29');
  expect(threeMonthsEarlier('2027-03-31')).toBe('2026-12-31');
  expect(threeMonthsEarlier('')).toBe('');
});

describe('room', () => {
  it('takes the one in the address, then the stored one, then a new one', () => {
    expect(roomFrom('?room=abcdefgh12', 'storedroom')).toBe('abcdefgh12');
    expect(roomFrom('?room=../x', 'storedroom')).toBe('storedroom');
    expect(roomFrom('', null)).toMatch(/^[a-z0-9]{16}$/);
  });
});

it('reads the address and falls back to the sign-offs', () => {
  expect(parse('#/7/section/payment')).toEqual({ plan: '7', page: 'section', section: 'payment' });
  expect(parse('#/7/nonsense').page).toBe('board');
  expect(parse('').page).toBe('board');
});

it('gives the colleague a value that differs from both the plan and the draft', () => {
  const a = (o: Partial<Answer>) => ({ kind: 'DATE', value: '', options: [], ...o }) as Answer;
  expect(colleagueValue(a({ value: '2028-02-15' }), '2028-02-22')).toBe('2028-02-29');
  for (const mine of ['1', '2', '3', '95.00', '94']) {
    for (const value of ['', '1', '2', '95.00']) {
      const v = colleagueValue(a({ kind: 'MONEY', value }), mine);
      expect(Number(v)).toBeGreaterThan(0);
      expect([Number(mine), Number(value)]).not.toContain(Number(v));
    }
  }
});
