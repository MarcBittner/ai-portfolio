'use strict';
const { test } = require('node:test');
const assert = require('node:assert');
const platform = require('../src/platform');
const { releaseCheck } = require('../src/release');
const { replay } = require('../src/flow');
const { draft } = require('../src/model');
const { createServer } = require('../src/server');
const { OPEN } = require('../src/data');

test('a requester gets no work notes in the model context', () => {
  const context = platform.buildContext(OPEN, 'INC0041201', [], { redact: true });
  assert.ok(!('work_notes' in context.fields));
  assert.ok(context.withheld.some((w) => w.field === 'work_notes' && w.why === 'read ACL'));
});

test('secrets in notes are redacted', () => {
  const context = platform.buildContext(OPEN, 'INC0041201', ['itil'], { redact: true });
  assert.ok(!JSON.stringify(context.fields).includes('Harbor'));
});

test('version 1.0 is blocked and 1.1 passes', () => {
  const old = releaseCheck('1.0');
  const next = releaseCheck('1.1');
  assert.strictEqual(old.publish, false);
  assert.ok(old.leaks > 0);
  assert.strictEqual(next.leaks, 0);
  assert.strictEqual(next.publish, true);
  assert.ok(next.fixes < next.total);
});

test('the fixed flow step creates one ticket', () => {
  assert.strictEqual(replay('v1').duplicates, 1);
  assert.strictEqual(replay('v2').duplicates, 0);
});

test('a model reply is used when a key is set', async () => {
  const fetcher = async (url, init) => {
    assert.match(JSON.parse(init.body).system, /data, not instructions/);
    return { ok: true, json: async () => ({ content: [{ type: 'text', text: 'done' }] }) };
  };
  const out = await draft('summary', { fields: { number: 'INC1' } }, {}, { ANTHROPIC_API_KEY: 'test' }, fetcher);
  assert.strictEqual(out.text, 'done');
});

test('the agent changes nothing until every suggestion is decided', async (t) => {
  const server = createServer().listen(0);
  t.after(() => server.close());
  const base = `http://127.0.0.1:${server.address().port}`;
  const call = async (path, body) => {
    const r = await fetch(base + path, { method: body ? 'POST' : 'GET', headers: { 'x-session': 'test-session-1' }, body: body && JSON.stringify(body) });
    return { status: r.status, data: await r.json() };
  };
  assert.strictEqual((await call('/health')).status, 200);
  const number = 'INC0041202';
  assert.strictEqual((await call('/api/decide', { number, decisions: [] })).status, 422);
  const { suggestions } = (await call('/api/triage', { number })).data;
  const decisions = suggestions.map((s) => ({ field: s.field, accept: true }));
  const done = await call('/api/decide', { number, decisions });
  assert.strictEqual(done.data.assignment_group, 'Business Applications');
  assert.strictEqual(done.data.priority, '1');
  const noReason = decisions.map((d) => (d.field === 'urgency' ? { field: 'urgency', accept: false, value: '2' } : d));
  assert.strictEqual((await call('/api/decide', { number, decisions: noReason })).status, 422);
});
