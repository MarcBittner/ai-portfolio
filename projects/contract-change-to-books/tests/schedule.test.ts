import { expect, test } from 'bun:test';
import { cents, usd } from '../src/lib/money';
import { earnedInMonth, earnedThrough, isDate, monthEnd, monthsBetween, prorate } from '../src/lib/server/schedule';

test('added seats are charged by the day for what is left of the term', () => {
  const p = prorate({ seats: 6, seatPriceCents: 120_000, effective: '2026-09-16', start: '2026-01-01', end: '2026-12-31' });
  expect(p).toEqual({ days: 107, termDays: 365, cents: 211_068 });
});

test('months add up to the contract line to the cent, whatever the start day', () => {
  for (let day = 1; day <= 30; day++) {
    for (const amount of [1, 100, 211_068, 999_999]) {
      const line = { cents: amount, start: `2026-09-${String(day).padStart(2, '0')}`, end: '2026-12-31' };
      const sum = monthsBetween('2026-01', '2026-12').reduce((t, m) => t + earnedInMonth(line, m), 0);
      expect(sum).toBe(amount);
    }
  }
});

test('nothing is earned before the start or beyond the end', () => {
  const line = { cents: 211_068, start: '2026-09-16', end: '2026-12-31' };
  expect(earnedThrough(line, '2026-09-15')).toBe(0);
  expect(earnedThrough(line, '2026-09-30')).toBe(29_589);
  expect(earnedThrough(line, '2027-03-01')).toBe(211_068);
});

test('dates', () => {
  expect(monthEnd('2028-02')).toBe('2028-02-29');
  expect(isDate('2026-02-30')).toBe(false);
  expect(isDate('2026-09-16')).toBe(true);
  expect(isDate('tomorrow')).toBe(false);
});

test('money is read and written without floating point', () => {
  expect(usd(1_234_567)).toBe('$12,345.67');
  expect(usd(-5)).toBe('-$0.05');
  expect(cents('2,110.68')).toBe(211_068);
  expect(cents('19.9')).toBe(1_990);
  expect(cents('1.234')).toBeNull();
  expect(cents('-3')).toBeNull();
});
