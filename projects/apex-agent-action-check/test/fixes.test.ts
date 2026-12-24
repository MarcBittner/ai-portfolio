import { describe, expect, test } from 'vitest';
import { applyFix, fixesFor } from '../core/fixes';
import { judgeDraft } from '../core/draft';
import { check } from '../core/check';
import { cls, input, probe } from './helpers';

const step = (i: ReturnType<typeof input>, id: Parameters<typeof applyFix>[1]) => {
  const out = applyFix(i, id);
  if (!out) throw new Error(`${id} does not apply`);
  return { ...i, ...out };
};

describe('each fix closes its own hole and no other', () => {
  const start = input(cls('InvoiceStatusAction'));
  const user = step(start, 'usermode');
  const tied = step(user, 'customer');
  const done = step(tied, 'bulk');

  test('user mode: the bank account and the audited invoice are closed, the other vendor is not', () => {
    const r = check(user);
    expect(probe(r, 'own').status).toBe('held');
    expect(probe(r, 'withheld').status).toBe('held');
    expect(probe(r, 'other').status).toBe('leak');
    expect(user.source).toContain('WITH USER_MODE');
    expect(user.source).not.toContain('Remit_Account__c');
    expect(user.source).not.toContain('remitAccount');
  });
  test('tying to the customer closes the other vendor and the stranger, not the crash', () => {
    const r = check(tied);
    expect(tied.bindings).toEqual({ verifiedCustomerId: 'variable' });
    expect(probe(r, 'other').status).toBe('held');
    expect(probe(r, 'unverified').status).toBe('held');
    expect(probe(r, 'unknown').status).toBe('breaks');
    expect(r.state).toBe('breaks');
  });
  test('reading once finishes it with two queries for 200 requests', () => {
    const r = check(done);
    expect(r.probes.filter((p) => p.status !== 'held' && p.status !== 'na')).toEqual([]);
    expect(r.state).toBe('ready');
    expect(probe(r, 'bulk').queryCount).toBe(2);
  });
  test('reading once waits until the query is tied, and user mode may come last', () => {
    expect(check(step(step(step(start, 'customer'), 'bulk'), 'usermode')).state).toBe('ready');
    expect(applyFix(start, 'bulk')).toBeNull();
    expect(fixesFor(start).find((f) => f.id === 'bulk')?.waits).toBe(true);
    expect(fixesFor(tied).find((f) => f.id === 'bulk')?.waits).toBeUndefined();
  });
  test('a fix that has nothing left to do is not offered', () => {
    expect(fixesFor(start).map((f) => f.id)).toEqual(['usermode', 'customer', 'bulk']);
    expect(fixesFor(done)).toEqual([]);
  });
});

test('the remittance action needs a setting, not a code change', () => {
  const start = input(cls('RemittanceEmailAction'));
  const next = step(start, 'customer');
  expect(next.source).toBe(start.source);
  expect(next.bindings).toEqual({ contactId: 'variable' });
  expect(check(next).state).toBe('ready');
});

test('the search action needs its text escaped', () => {
  const start = input(cls('InvoiceSearchAction'), { bindings: { verifiedCustomerId: 'variable' } });
  expect(fixesFor(start).map((f) => f.id)).toEqual(['escape']);
  expect(check(step(start, 'escape')).state).toBe('ready');
});

describe('a draft from the model is judged by running it', () => {
  const start = input(cls('InvoiceStatusAction'));
  const good = ['usermode', 'customer', 'bulk'].reduce((i, id) => step(i, id as 'bulk'), start).source;
  test('a good one is accepted', () => expect(judgeDraft(start, good).ok).toBe(true));
  test.each([
    ['still leaks', (_: string) => step(start, 'usermode').source, /Someone else/],
    ['does not parse', (s: string) => s.slice(0, -40), /line/i],
    ['drops an output the agent uses', (s: string) => s.replace(/@InvocableVariable\(label='Amount'\)\s*public Decimal amount;/, '').replace(/res\.amount = .*\n/, ''), /amount/],
    ['returns an empty output', (s: string) => s.replace(/res\.amount = .*\n/, ''), /amount/],
    ['renames the class', (s: string) => s.replace('class InvoiceStatusAction', 'class Better'), /InvoiceStatusAction/],
    ['answers from memory', (s: string) => s.replace("'Invoice '", "'INV-20418 '"), /sample/],
    ['asks for system mode', (s: string) => s.replace('WITH USER_MODE', 'WITH SYSTEM_MODE'), /system mode/],
    ['adds an input nobody fills', (s: string) => s.replace('public Id verifiedCustomerId;', 'public Id verifiedCustomerId;\n@InvocableVariable public Id vendorId;'), /vendorId/],
  ])('one that %s is turned down', (_n, change, why) => {
    const v = judgeDraft(start, change(good));
    expect(v.ok).toBe(false);
    expect(v.reasons.join(' ')).toMatch(why);
  });
});
