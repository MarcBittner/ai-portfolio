import { test } from 'node:test';
import assert from 'node:assert/strict';
import { newRequest, advance, done, proofPaper, PERSON } from '../src/deletion.js';

test('the request stays open until each system has proved it', () => {
  const req = newRequest();
  advance(req);
  assert.equal(done(req), false);
  assert.equal(req.systems.payments.state, 'retry');
  assert.equal(req.systems.cms.state, 'retry', 'a "done" answer with a copy left behind is not proof');
  assert.equal(proofPaper(req), null);
  advance(req);
  assert.equal(done(req), false);
  advance(req);
  assert.equal(done(req), true);
});

test('afterwards nothing identifies the person, kept records stay, others are untouched', () => {
  const req = newRequest();
  const others = (data) => JSON.stringify(Object.values(data).flat().filter((r) => /Okafor|sam\.|A-31744|b20d44e8|9Qm2|0187/.test(JSON.stringify(r))));
  const before = others(req.data);
  for (let i = 0; i < 3; i++) advance(req);
  const all = JSON.stringify(req.data);
  for (const id of Object.values(PERSON)) assert.ok(!all.includes(id), id);
  assert.equal(others(req.data), before);
  assert.equal(req.data.orders.filter((r) => r.name === req.alias).length, 2);
  const paper = proofPaper(req);
  for (const id of Object.values(PERSON)) assert.ok(!paper.includes(id), id);
  assert.match(paper, /Orders: 0 removed, 2 kept without identity, 0 still identifiable/);
  assert.match(paper, /Payment vendor: 1 removed, 1 kept without identity, 0 still identifiable, 3 tries/);
});
