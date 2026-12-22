import assert from 'node:assert/strict';
import { test } from 'node:test';
import { SPECS } from '../src/changes.ts';
import { act, casesFor, fresh, grant, view, type State } from '../src/gate.ts';

const item = (s: State, id: string) => view(s).items.find(i => i.id === id)!;

function ship(s: State, id: string) {
  act(s, id, 'checks', 'Ana');
  for (const who of ['Ana', 'Chi', 'Ben']) {
    if (item(s, id).stage === 'review' && who !== item(s, id).owner) act(s, id, 'approve', who);
  }
  act(s, id, 'canary', 'Ana');
}

test('a wrong agent unit conversion is stopped by the spec case, the revision passes', () => {
  const s = fresh();
  act(s, 'CHG-101', 'checks', 'Ana');
  assert.equal(item(s, 'CHG-101').stage, 'blocked');
  act(s, 'CHG-101', 'revise', 'Ana');
  act(s, 'CHG-101', 'checks', 'Ana');
  assert.equal(item(s, 'CHG-101').stage, 'review');
});

test('the prompter cannot approve their own agent change', () => {
  const s = fresh();
  act(s, 'CHG-104', 'checks', 'Ana');
  assert.throws(() => act(s, 'CHG-104', 'approve', 'Ana'), /someone else/);
});

test('a result-changing change needs two people and one clinical signer', () => {
  const s = fresh();
  act(s, 'CHG-104', 'checks', 'Ana');
  assert.ok(item(s, 'CHG-104').report!.changed > 0);
  act(s, 'CHG-104', 'approve', 'Ben');
  act(s, 'CHG-104', 'approve', 'Dev');
  assert.equal(item(s, 'CHG-104').stage, 'review');
  act(s, 'CHG-104', 'approve', 'Chi');
  assert.equal(item(s, 'CHG-104').stage, 'canary');
  assert.throws(() => grant(s, 'Ben', 'Chi'), /Only the lead/);
  grant(s, 'Ben', 'Ana');
});

test('the canary rolls back what the checks missed, and the next revision ships', () => {
  const s = fresh();
  ship(s, 'CHG-102');
  assert.equal(item(s, 'CHG-102').stage, 'blocked');
  assert.equal(item(s, 'CHG-102').canary!.rolledBack, true);
  act(s, 'CHG-102', 'revise', 'Ana');
  assert.equal(item(s, 'CHG-102').cases.length, 2);
  ship(s, 'CHG-102');
  assert.equal(item(s, 'CHG-102').stage, 'live');
});

test('every change can reach production in any order', () => {
  for (const order of [SPECS, [...SPECS].reverse()]) {
    const s = fresh();
    for (const spec of order) {
      for (let rev = 0; rev < spec.revisions.length; rev++) {
        ship_or_revise(s, spec.id);
      }
      assert.equal(item(s, spec.id).stage, 'live', `${spec.id} with ${casesFor(spec, spec.revisions.length - 1).length} cases`);
    }
  }
});

function ship_or_revise(s: State, id: string) {
  if (item(s, id).stage === 'live') return;
  if (item(s, id).stage === 'blocked') act(s, id, 'revise', 'Ana');
  act(s, id, 'checks', 'Ana');
  if (item(s, id).stage === 'blocked') return;
  for (const who of ['Ana', 'Chi', 'Ben']) {
    if (item(s, id).stage === 'review' && who !== item(s, id).owner) act(s, id, 'approve', who);
  }
  act(s, id, 'canary', 'Ana');
}
