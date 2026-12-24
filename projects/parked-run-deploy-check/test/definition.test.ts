import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parse, resolve, holds, DefinitionError } from '../src/definition';
import { SAMPLES } from '../src/samples';

const base = SAMPLES[0].source;
const errors = (src: string): string[] => {
  try { parse(src); return []; } catch (e) { assert.ok(e instanceof DefinitionError, String(e)); return e.problems; }
};

test('every sample definition is valid and every sample change really changes something', () => {
  for (const w of SAMPLES) {
    assert.deepEqual(errors(w.source), []);
    for (const d of w.drafts) { assert.deepEqual(errors(d.source), [], d.id); assert.notEqual(d.source, w.source); }
  }
});

test('a refund that no approval covers is refused', () => {
  const src = base.replace(/ {2}- id: lead_ok[\s\S]*?\n\n/, '');
  assert.match(errors(src).join(), /refund.*approval/);
});

test('an approval may not promise something it cannot know yet', () => {
  const src = base.replace('"{{ order.id }}", amount: "{{ order.total }}"', '"{{ order.id }}", amount: "{{ goodwill.ref }}"');
  assert.match(errors(src).join(), /goodwill/);
});

test('broken input gives a readable list, not a crash', () => {
  for (const [src, want] of [
    ['', /empty/], ['steps: [', /line/], ['just text', /workflow/], ['[]', /workflow/],
    [base.replace('orders.get', 'orders.fetch'), /orders\.fetch/],
    [base.replace('{{ order.name }}', '{{ ordr.name }}'), /ordr/],
    [base.replace('{{ order.name }}', '{{ order.nme }}'), /nme/],
    [base.replace('id: goodwill', 'id: order'), /twice/],
    [base.replace('order.days_late > 7', 'order.days_late is late'), /if/],
    [base.replace('source: linear', 'source: fax'), /fax/],
    [base.replace('for: refund', 'for: nothing'), /nothing/],
    ['workflow: refund-request\nsteps: 5', /steps/],
    [base.replace('    tool: orders.get\n', '    tool: orders.get\n    model: x\n'), /exactly one/],
    ['x'.repeat(30000), /long/],
  ] as [string, RegExp][]) assert.match(errors(src).join('\n'), want, src.slice(0, 60));
});

test('templates keep numbers as numbers and write money as money', () => {
  const ctx = { order: { total: 70, id: 'A' } };
  assert.equal(resolve('{{ order.total }}', ctx), 70);
  assert.equal(resolve('pay {{ order.total | usd }} for {{order.id}}', ctx), 'pay $70.00 for A');
  assert.throws(() => resolve('{{ order.nope }}', ctx), /order\.nope/);
  assert.throws(() => resolve('{{ order.constructor }}', ctx), /order\.constructor/);
});

test('conditions', () => {
  const ctx = { o: { n: 150, s: 'major' } };
  assert.equal(holds('o.n > 150', ctx), false);
  assert.equal(holds('o.n >= 150 and o.s == "major"', ctx), true);
  assert.equal(holds('o.s != "major"', ctx), false);
});
