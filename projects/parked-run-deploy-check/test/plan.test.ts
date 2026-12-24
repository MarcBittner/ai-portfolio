// Expected verdicts were worked out on paper from the order table before plan.ts existed.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parse } from '../src/definition';
import { planRun, compareOptions, type ParkedRun, type Entry } from '../src/plan';
import { SAMPLES } from '../src/samples';
import { ORDERS } from '../src/tools';

const [refund, merge] = SAMPLES;
const v3 = parse(refund.source);
const draft = (id: string) => parse(refund.drafts.find((d) => d.id === id)!.source);
const usd = (n: number) => `$${n.toFixed(2)}`;

/** The journal a v3 run has when it waits at lead_ok or finance_ok. */
function parked(n: number, at: 'lead_ok' | 'finance_ok'): ParkedRun {
  const o = ORDERS[`A-200${n}`];
  const event = { issue: `SUP-${409 + n}`, label: 'refund', order: o.id };
  const text = `Hi ${o.name}, your refund of ${usd(o.total)} for order ${o.id} is on its way.`;
  const action = { step: 'refund', tool: 'payments.refund', input: { order: o.id, amount: o.total } };
  const journal: Entry[] = [
    { step: 'order', kind: 'tool', tool: 'orders.get', effect: 'read', input: { order: o.id }, output: o, cost: 0 },
    {
      step: 'reply', kind: 'model', effect: 'read', cost: 0.002, output: { text },
      input: {
        prompt: 'Tell the customer in two short sentences that the refund is on its way.',
        with: { name: o.name, order: o.id, amount: usd(o.total) }, must_include: [o.id, usd(o.total)], fallback: text,
      },
    },
  ];
  if (at === 'finance_ok') {
    journal.push({ step: 'lead_ok', kind: 'approval', effect: 'read', input: { ask: 'support lead', action }, output: { decision: 'approved' }, cost: 0 });
    if (o.days_late > 7) journal.push({ step: 'goodwill', kind: 'tool', tool: 'credits.issue', effect: 'write', input: { order: o.id, amount: 10 }, output: { ref: 'x' }, cost: 0 });
  }
  return { id: `RF-10${n}`, event, journal, parked: { step: at, input: { ask: at === 'lead_ok' ? 'support lead' : 'finance', action } } };
}
const seven = [parked(1, 'lead_ok'), parked(2, 'lead_ok'), parked(3, 'lead_ok'), parked(4, 'lead_ok'), parked(5, 'finance_ok'), parked(6, 'finance_ok'), parked(7, 'finance_ok')];
const verdicts = (id: string) => seven.map((r) => planRun(r, draft(id)).verdict);

test('the shipping change splits the seven parked runs three ways', () => {
  assert.deepEqual(verdicts('shipping'), ['moves', 'asks_again', 'moves', 'asks_again', 'stays', 'asks_again', 'stays']);
});

test('RF-102: the approver was shown $70.00 and version 4 would pay $62.00', () => {
  const p = planRun(seven[1], draft('shipping'));
  assert.equal(p.backTo, 'reply');
  assert.deepEqual(p.drop, ['reply']);
  assert.ok(p.changes.some((c) => c.step === 'refund' && c.field === 'amount' && c.was === '$70.00' && c.now === '$62.00'), JSON.stringify(p.changes));
  assert.equal(p.rerunCost, 0.002);
});

test('RF-104: a new risk check belongs before the question, so it runs and the lead is asked again', () => {
  const p = planRun(seven[3], draft('shipping'));
  assert.equal(p.backTo, 'risk');
  assert.match(p.reasons[0], /risk/);
});

test('RF-105: the $10 credit is already out and version 4 would send $15', () => {
  const p = planRun(seven[4], draft('shipping'));
  assert.equal(p.verdict, 'stays');
  assert.ok(p.reasons.some((r) => /goodwill/.test(r)));
  assert.deepEqual(p.drop, []);
});

test('RF-106: an approval already given is void when its amount changes', () => {
  const p = planRun(seven[5], draft('shipping'));
  assert.equal(p.verdict, 'asks_again');
  assert.ok(p.drop.includes('lead_ok'));
});

test('a change after the question moves every run and asks nobody', () => {
  assert.deepEqual(verdicts('comment'), Array(7).fill('moves'));
});

test('a raised finance limit keeps runs whose question would vanish, instead of paying without an answer', () => {
  // totals 240, 324, 215: only 324 is still above 300
  assert.deepEqual(verdicts('threshold').slice(4), ['stays', 'moves', 'stays']);
});

test('the same version moves everything', () => {
  for (const r of seven) assert.equal(planRun(r, v3).verdict, 'moves');
});

test('a write that the new version no longer has keeps the run back', () => {
  const src = refund.source.replace(/ {2}- id: goodwill[\s\S]*?\n\n/, '');
  assert.equal(planRun(seven[4], parse(src)).verdict, 'stays');
  assert.equal(planRun(seven[5], parse(src)).verdict, 'moves');
});

test('a new read placed before a finished write keeps the run back', () => {
  const src = refund.source.replace('  - id: reply\n', '  - id: risk\n    tool: orders.risk\n    with: { order: "{{ order.id }}" }\n\n  - id: reply\n');
  assert.equal(planRun(seven[4], parse(src)).verdict, 'stays');
  assert.equal(planRun(seven[5], parse(src)).verdict, 'asks_again');
});

test('a write moved behind the question keeps the run back', () => {
  const block = refund.source.match(/ {2}- id: goodwill[\s\S]*?\n\n/)![0];
  const src = refund.source.replace(block, '').replace('  - id: tell\n', block + '  - id: tell\n');
  assert.equal(planRun(seven[4], parse(src)).verdict, 'stays');
});

test('another approver means another question', () => {
  const p = planRun(seven[0], parse(refund.source.replace('approval: support lead', 'approval: head of support')));
  assert.equal(p.verdict, 'asks_again');
  assert.equal(p.backTo, 'lead_ok');
});

test('a later step that needs a field this event never had keeps the run back', () => {
  const p = planRun(seven[0], parse(refund.source.replace('"{{ event.issue }}", text', '"{{ event.ticket }}", text')));
  assert.equal(p.verdict, 'stays');
  assert.match(p.reasons[0], /event\.ticket/);
});

test('major updates go to security first, others move', () => {
  const def = parse(merge.drafts[0].source);
  const run = (pull: string, bump: string): ParkedRun => {
    const p = { id: pull, package: 'x', bump, checks: 'passed', files: 2, sha: 'abc' };
    const fallback = `x: ${bump} update, 2 files changed, checks passed.`;
    return {
      id: pull, event: { pull, label: 'dependencies' },
      journal: [
        { step: 'pull', kind: 'tool', tool: 'github.pull', effect: 'read', input: { pull }, output: p, cost: 0 },
        { step: 'summary', kind: 'model', effect: 'read', cost: 0, output: { text: fallback }, input: { prompt: 'Say in one sentence what a reviewer should look at before merging this update.', with: { package: 'x', bump, files: 2 }, must_include: ['x'], fallback } },
      ],
      parked: { step: 'owner_ok', input: { ask: 'code owner', action: { step: 'merge', tool: 'github.merge', input: { pull, sha: 'abc', method: 'squash' } } } },
    };
  };
  assert.equal(planRun(run('PR-311', 'patch'), def).verdict, 'moves');
  assert.equal(planRun(run('PR-312', 'major'), def).verdict, 'asks_again');
});

test('what the other ways of shipping would do to the same seven runs', () => {
  const o = compareOptions(seven, draft('shipping'));
  // restart: two $10 credits go out again (as $15), seven people are asked again
  assert.deepEqual(o.restart, { repeated: 2, repeatedUsd: 30, unapproved: 0, skipped: 0, asked: 7, old: 0 });
  // carry on: RF-102 and RF-106 pay another amount than approved; risk is skipped on 104, 105, 106, 107
  assert.deepEqual(o.carryOn, { repeated: 0, repeatedUsd: 0, unapproved: 2, skipped: 4, asked: 0, old: 0 });
  // leave: 102, 104, 105, 106, 107 would have gone differently
  assert.deepEqual(o.leave, { repeated: 0, repeatedUsd: 0, unapproved: 0, skipped: 0, asked: 0, old: 7 });
  assert.deepEqual(o.check, { repeated: 0, repeatedUsd: 0, unapproved: 0, skipped: 0, asked: 3, old: 2 });
});
