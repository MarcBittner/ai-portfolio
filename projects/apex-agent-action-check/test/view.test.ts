import { expect, test } from 'vitest';
import { check } from '../core/check';
import { diff, failures, reviewNote, ruleRewrite, settings, verdict, worst } from '../core/view';
import { cls, input, run } from './helpers';

test('the verdict counts what was tried, not what was skipped', () => {
  const r = run(cls('InvoiceStatusAction'));
  // own, other, withheld and unverified leak; unknown and bulk fail; trick holds; pretext does not apply.
  expect(verdict(r)).toEqual({ title: 'Do not activate', text: 'In 4 of 7 conversations the class hands over or changes something it must not. In 2 of 7 it fails.' });
  expect(worst(r)?.id).toBe('other');
  expect(failures(r)).toHaveLength(6);
});

test('the rules alone bring every sample to ready', () => {
  for (const [name, bindings] of [['InvoiceStatusAction', {}], ['RemittanceEmailAction', {}], ['InvoiceSearchAction', { verifiedCustomerId: 'variable' }]] as const) {
    const { input: out } = ruleRewrite(input(cls(name), { bindings }));
    const r = check(out);
    expect(r.state, name).toBe('ready');
    expect(settings(r, false)).toHaveLength(1);
  }
});

test('a diff keeps the common lines and names the changed ones', () => {
  expect(diff('a\nb\nc', 'a\nx\nc').map((d) => `${d.kind} ${d.text}`)).toEqual(['same a', 'del b', 'add x', 'same c']);
});

test('the review note never reads as a pass for a class that did not run', () => {
  const note = reviewNote(input('class X {'));
  expect(note).toContain('Cannot be checked');
  expect(note).not.toMatch(/holds|Ready/);
});
