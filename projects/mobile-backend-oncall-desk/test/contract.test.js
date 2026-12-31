import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { check, CHANGES } from '../src/contract.js';

test('a change an old app cannot read is held back, naming the field', () => {
  const r = check('price-object');
  assert.equal(r.ships, false);
  assert.deepEqual(r.apps.find((a) => a.id === 'shopper-4.8').breaks.map((b) => b.path), ['price']);
});

test('every change passes when the old fields are kept, and an added field passes anyway', () => {
  for (const id of Object.keys(CHANGES)) assert.equal(check(id, true).ships, true, id);
  assert.equal(check('add-promotions').ships, true);
  assert.equal(check('rename-stock').ships, false);
  assert.equal(check('name-null').ships, false);
});

test('the pipeline step exits 1 on a breaking change', () => {
  const gate = (change) => execFileSync(process.execPath, ['src/contract-gate.js'], { env: { ...process.env, CHANGE: change }, stdio: 'pipe' });
  gate('add-promotions');
  assert.throws(() => gate('price-object'), (e) => e.status === 1);
});
