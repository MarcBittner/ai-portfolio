import assert from 'node:assert/strict';
import { test } from 'node:test';
import { assertMove, quotes, sign, verified } from '../src/domain';

test('quotes are whole cents, cheapest first, and claim-free years lower them', () => {
  const none = quotes(55000, 0);
  const five = quotes(55000, 5);
  assert.ok(none.every((q) => Number.isInteger(q.premiumCents)));
  assert.deepEqual([...none].sort((a, b) => a.premiumCents - b.premiumCents), none);
  assert.ok(five[0].premiumCents < none[0].premiumCents);
  assert.throws(() => quotes(100, 0), /Car value/);
  assert.throws(() => quotes(55000, 9), /Claim-free/);
});

test('an order cannot skip the identity check or leave a final state', () => {
  assert.throws(() => assertMove('QUOTED', 'PAID'));
  assert.throws(() => assertMove('COVERED', 'REFUNDED'));
  assert.doesNotThrow(() => assertMove('PAID', 'COVERED'));
});

test('a changed webhook body or wrong secret fails verification', () => {
  const sig = sign('{"amountCents":1}', 's');
  assert.ok(verified('{"amountCents":1}', sig, 's'));
  assert.ok(!verified('{"amountCents":2}', sig, 's'));
  assert.ok(!verified('{"amountCents":1}', sig, 'other'));
  assert.ok(!verified('{"amountCents":1}', '', 's'));
});
