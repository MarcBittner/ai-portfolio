import { addBankingDays, isEighteen } from 'gift-flow';
import { expect, test } from 'vitest';

test('the birthday starts at midnight where the student lives', () => {
  // Midnight of 12 March 2027 in Denver is 07:00 UTC, in Auckland it is 11:00 UTC on the day before.
  expect(isEighteen('2009-03-12', 'America/Denver', new Date('2027-03-12T06:59:59Z'))).toBe(false);
  expect(isEighteen('2009-03-12', 'America/Denver', new Date('2027-03-12T07:00:00Z'))).toBe(true);
  expect(isEighteen('2009-03-12', 'Pacific/Auckland', new Date('2027-03-11T10:59:59Z'))).toBe(false);
  expect(isEighteen('2009-03-12', 'Pacific/Auckland', new Date('2027-03-11T11:00:00Z'))).toBe(true);
});
test('born on 29 February: 18 on 1 March', () => {
  expect(isEighteen('2008-02-29', 'UTC', new Date('2026-02-28T23:59:59Z'))).toBe(false);
  expect(isEighteen('2008-02-29', 'UTC', new Date('2026-03-01T00:00:00Z'))).toBe(true);
});
test('two banking days after a Friday is Tuesday', () => {
  expect(addBankingDays(new Date('2027-03-12T16:00:00Z'), 2).toISOString()).toBe('2027-03-16T16:00:00.000Z');
});
