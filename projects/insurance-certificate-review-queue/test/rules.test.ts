import assert from 'node:assert/strict';
import { test } from 'node:test';
import { CUSTOMERS, generate } from '../src/data.ts';
import { correctionRequest, evaluate, problemCount, type Certificate } from '../src/rules.ts';

const harbor = CUSTOMERS[0]!;
const START = '2030-03-01';
const good = (): Certificate => ({
  holderName: harbor.holderName,
  policies: harbor.requirements.map((r) => ({
    coverage: r.coverage,
    limit: r.minLimit,
    expiresOn: START,
    additionalInsured: true,
    waiverOfSubrogation: true,
  })),
});
const failed = (c: Certificate) => evaluate(c, harbor, START).filter((x) => !x.ok).map((x) => x.requirement);

test('a certificate at the limit that ends on the start date passes', () => {
  assert.deepEqual(failed(good()), []);
});

test('one dollar short fails and names the amount to reach', () => {
  const c = good();
  c.policies[0]!.limit -= 1;
  const check = evaluate(c, harbor, START).find((x) => !x.ok)!;
  assert.equal(check.requirement, 'General liability');
  assert.match(check.fix!, /\$1,000,000/);
});

test('a policy that ends the day before work starts fails', () => {
  const c = good();
  c.policies[1]!.expiresOn = '2030-02-28';
  assert.deepEqual(failed(c), ['Auto liability']);
});

test('missing coverage, wrong holder and missing endorsement are each reported', () => {
  const c = good();
  c.holderName = 'Harbor Point';
  c.policies[0]!.additionalInsured = false;
  c.policies.splice(2, 1);
  assert.deepEqual(failed(c), ['Certificate holder', "Workers' compensation", 'Additional insured']);
});

test('the correction request lists only what failed', () => {
  const c = good();
  c.policies[0]!.additionalInsured = false;
  const text = correctionRequest('Alder Electrical', evaluate(c, harbor, START), '');
  assert.equal(text.split('\n').length, 2);
  assert.match(text, /additional insured/);
});

test('stored problem counts match the rules', () => {
  const { submissions } = generate(new Date('2030-01-01T12:00:00Z'), 24, 50);
  for (const s of submissions) {
    const customer = CUSTOMERS.find((c) => c._id === s.customerId)!;
    assert.equal(s.problems, problemCount(evaluate(s, customer, s.startsOn)), s._id);
  }
  assert.ok(submissions.some((s) => s.status === 'pending' && s.problems > 0));
  assert.ok(submissions.every((s) => s.status === 'pending' || s.problems === 0));
});
