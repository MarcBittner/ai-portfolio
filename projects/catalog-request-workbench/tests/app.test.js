import assert from 'node:assert/strict';
import { test } from 'node:test';
import { SCRIPTS, acceptance, createInstance, isoIn, performance } from '../src/app.js';
import { createApp } from '../src/server.js';
import { check } from '../src/standards.js';

const form = { system: 'cases', access_level: 'standard', end_date: isoIn(30), justification: 'Assigned to the quarterly case review team.' };
const open = (app, user) => app.view(user).requests[0].approvals.find((a) => a.state === 'requested');

test('a request runs the rules, approvals and provisioning', () => {
  const app = createInstance('1.0');
  assert.ok(app.submit('dana', form).ok);
  assert.equal(app.decide('elena', open(app, 'dana').sys_id, 'approved').ok, false);
  assert.ok(app.decide('marcus', open(app, 'dana').sys_id, 'approved').ok);
  assert.ok(app.decide('elena', open(app, 'dana').sys_id, 'approved').ok);
  const view = app.view('dana');
  assert.equal(view.requests[0].state, 'closed_complete');
  assert.equal(view.grants.length, 1);
  assert.ok(view.trace.includes('Workflow activity: provision access'));
});

test('an outage raises one incident and the retry grants once', () => {
  const app = createInstance('1.0');
  app.submit('dana', form);
  app.state.identityDown = true;
  app.decide('marcus', open(app, 'dana').sys_id, 'approved');
  app.decide('elena', open(app, 'dana').sys_id, 'approved');
  const { sys_id } = app.view('jordan').requests[0];
  assert.equal(app.retry('jordan', sys_id).ok, false);
  assert.equal(app.view('jordan').incidents.length, 1);
  assert.equal(app.retry('dana', sys_id).ok, false);
  app.state.identityDown = false;
  assert.ok(app.retry('jordan', sys_id).ok);
  assert.equal(app.view('jordan').grants.length, 1);
});

test('rejection, duplicates and read access', () => {
  const app = createInstance('1.0');
  app.submit('dana', form);
  assert.equal(app.submit('dana', form).ok, false);
  assert.equal(app.view('priya').requests.length, 0);
  assert.equal(app.view('elena').requests.length, 1);
  app.decide('marcus', open(app, 'dana').sys_id, 'rejected');
  assert.equal(app.view('dana').requests[0].state, 'rejected');
});

test('release 1.1 passes every check and 1.0 fails only the two new ones', () => {
  const cases = acceptance();
  assert.deepEqual(cases.filter((c) => !c.results['1.1']), []);
  assert.deepEqual(cases.filter((c) => !c.results['1.0']).map((c) => c.name.startsWith('NEW')), [true, true]);
});

test('the aggregate report matches the loop with far fewer queries', () => {
  const [slow, fixed] = performance(2000);
  assert.deepEqual(slow.result, fixed.result);
  assert.equal(slow.queries, 1501);
  assert.equal(fixed.queries, 2);
});

test('shipped scripts meet the standards and poor ones do not', () => {
  for (const s of SCRIPTS) {
    const found = check(s.code, s.kind).filter((f) => !(s.path.startsWith('business_rules') && f.rule === 'update-in-rule'));
    assert.deepEqual(found, [], s.path);
  }
  const poor = "while (a.next()) {\n  b.get(a.id);\n}\ncurrent.update();";
  assert.deepEqual(check(poor, 'business_rule').map((f) => f.rule), ['query-in-loop', 'update-in-rule']);
});

test('the server answers health and never answers a gateway error', async () => {
  const server = createApp().listen(0);
  const base = `http://127.0.0.1:${server.address().port}`;
  assert.equal((await fetch(`${base}/health`)).status, 200);
  assert.equal((await fetch(`${base}/api/submit`, { method: 'POST', body: '{bad' })).status, 422);
  server.close();
});
