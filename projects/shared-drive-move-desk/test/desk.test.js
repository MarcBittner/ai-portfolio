'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createDesk } = require('../server/desk');
const { createServer } = require('../server');
const { FILES, SCRIPT_DIR } = require('../server/google');

const CHOICES = { 'f-hr': 'own-drive', 'f-vendor': 'drop-guest', 'f-fin': 'limited' };

function decided(choices = CHOICES) {
  const desk = createDesk();
  for (const [id, choice] of Object.entries(choices)) desk.decide(id, choice);
  return desk;
}

function moveAll(desk) {
  let state = desk.run();
  let batches = 1;
  while (state.run.seen < state.run.total && batches < 10) { state = desk.run(); batches++; }
  return { state, batches };
}

test('folders narrower than the site, and guests, block the run until decided', () => {
  const desk = createDesk();
  assert.deepEqual(desk.state().undecided, ['/Staff cases', '/Vendor contracts', '/Settlement approvals']);
  assert.throws(() => desk.run(), /Decide these folders first/);
  assert.throws(() => desk.decide('f-hr', 'drop-guest'), /no such choice/);
});

test('the move runs in several batches, retries, and does not duplicate a saved file', () => {
  const { state, batches } = moveAll(decided());
  assert.ok(batches >= 3);
  const log = state.run.log.join('\n');
  assert.match(log, /time budget reached/);
  assert.match(log, /retry 1 for \/Open claims\/adjuster-handbook\.pdf/);
  assert.match(log, /already in Drive, skipped: \/Vendor contracts\/towing-agreement\.pdf/);
  assert.equal(state.run.seen, state.run.total);
});

test('verification lists what needs cleanup and recopy clears what it can', () => {
  const desk = decided();
  const { state } = moveAll(desk);
  const byId = Object.fromEntries(state.check.findings.map((f) => [f.id, f]));
  assert.deepEqual(Object.keys(byId).sort(), ['d-01', 'd-04', 'd-06', 'd-13', 'site']);
  assert.match(byId['d-01'].what, /Size differs/);
  assert.match(byId['d-06'].what, /423/);
  assert.match(byId.site.what, /claims-readers@harbor\.example is missing/);
  desk.fix('d-01');
  desk.fix('d-06');
  const after = desk.fix('d-04');
  assert.deepEqual(after.check.findings.map((f) => f.id), ['d-13', 'site']);
  assert.equal(after.check.matched, after.check.checked);
  assert.throws(() => desk.fix('site'), /admin console/);
});

test('limited and separate-drive folders do not inherit site members', () => {
  const { state } = moveAll(decided());
  assert.ok(!state.check.findings.some((f) => ['f-hr', 'f-fin', 'f-vendor'].includes(f.id)));
});

test('widening a folder is applied as chosen', () => {
  const { state } = moveAll(decided({ 'f-hr': 'widen', 'f-vendor': 'keep-guest', 'f-fin': 'widen' }));
  assert.ok(!state.check.findings.some((f) => ['f-hr', 'f-fin', 'f-vendor'].includes(f.id)));
});

test('the Apps Script form answers every recorded Power Apps case', () => {
  assert.ok(createDesk().parity().every((c) => c.same));
});

test('a submitted request writes a safe row and one email', () => {
  const desk = createDesk();
  const res = desk.request({ vendor: '=HYPERLINK("x")', amount: '50', neededBy: '2027-01-20' });
  assert.equal(res.id, 'PR-0001');
  assert.equal(res.row[2], '\'=HYPERLINK("x")');
  assert.equal(res.mail.to, 'team-lead@harbor.example');
  assert.equal(desk.request({ amount: '-1' }).ok, false);
});

test('every .gs file parses on its own', () => {
  for (const name of FILES) new Function(fs.readFileSync(path.join(SCRIPT_DIR, name), 'utf8'));
});

test('HTTP: health, plan and a blocked run', async (t) => {
  const server = createServer();
  await new Promise((r) => server.listen(0, r));
  t.after(() => server.close());
  const base = `http://127.0.0.1:${server.address().port}`;
  assert.equal((await fetch(`${base}/health`)).status, 200);
  assert.equal((await fetch(`${base}/`)).status, 200);
  assert.equal((await fetch(`${base}/api/run`, { method: 'POST' })).status, 409);
  assert.equal((await fetch(`${base}/constructor`)).status, 404);
  assert.equal((await fetch(`${base}/api/decide`, { method: 'POST', body: 'x' })).status, 400);
});
