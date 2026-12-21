import test from 'node:test';
import assert from 'node:assert/strict';
import { createApp } from '../server/app.js';
import { analyze, parseDiff } from '../server/analyzer.js';
import { SAMPLES } from '../server/samples.js';

const sample = (id) => SAMPLES.find((s) => s.id === id);

async function withServer(fn) {
  const server = createApp({ webRoot: '/nonexistent' }).listen(0);
  const base = `http://127.0.0.1:${server.address().port}`;
  const call = async (method, path, body) => {
    const r = await fetch(base + path, { method, headers: { 'content-type': 'application/json' }, body: body && JSON.stringify(body) });
    return { status: r.status, body: await r.json() };
  };
  try { await fn(call); } finally { server.close(); }
}

test('parseDiff tracks file and new line numbers', () => {
  const [f] = parseDiff(sample('session-reminders').diff);
  assert.equal(f.path, 'api/reminders.js');
  assert.equal(f.added[0].line, 11);
});

test('risky sample yields blockers, a major and the missing-test finding', () => {
  const { findings } = analyze(sample('session-reminders').diff);
  const rules = findings.map((f) => f.rule);
  for (const r of ['secret-in-code', 'sql-concat', 'sensitive-log', 'unvalidated-body', 'floating-promise', 'no-test']) assert.ok(rules.includes(r), r);
});

test('clean sample has no findings', () => {
  assert.deepEqual(analyze(sample('clean-change').diff).findings, []);
});

test('approval is refused until every blocker and major has a mentoring comment', async () => {
  await withServer(async (call) => {
    const { body: r } = await call('POST', '/api/reviews', { title: 't', diff: sample('session-reminders').diff });
    const denied = await call('POST', `/api/reviews/${r.id}/decision`, { decision: 'approve' });
    assert.equal(denied.status, 409);
    assert.deepEqual(denied.body.open.sort(), r.open.sort());
    let last;
    for (const id of r.open) last = await call('POST', `/api/reviews/${r.id}/comments`, { findingId: id, body: 'Because logs are retained, log the id instead.' });
    assert.equal(last.body.canApprove, true);
    const ok = await call('POST', `/api/reviews/${r.id}/decision`, { decision: 'approve' });
    assert.equal(ok.status, 200);
    assert.equal(ok.body.decision, 'approve');
  });
});

test('validation errors name the field', async () => {
  await withServer(async (call) => {
    assert.equal((await call('POST', '/api/reviews', { title: 'x', diff: 'nope' })).body.field, 'diff');
    const { body: r } = await call('POST', '/api/reviews', { title: 'x', diff: sample('session-reminders').diff });
    const short = await call('POST', `/api/reviews/${r.id}/comments`, { findingId: 'f1', body: 'fix' });
    assert.equal(short.status, 400);
    assert.equal(short.body.field, 'body');
    assert.equal((await call('GET', '/api/reviews/zzz')).status, 404);
  });
});

test('webhook ingests an opened pull request and ignores other actions', async () => {
  await withServer(async (call) => {
    const ok = await call('POST', '/api/webhooks/pull-request', { action: 'opened', pull_request: { title: 'wh', diff: sample('clean-change').diff, user: 'a' } });
    assert.equal(ok.status, 201);
    assert.equal(ok.body.source, 'webhook');
    assert.equal((await call('POST', '/api/webhooks/pull-request', { action: 'closed' })).status, 202);
  });
});

test('design doc requires every section, links to a review and can be accepted', async () => {
  await withServer(async (call) => {
    const { body: r } = await call('POST', '/api/reviews', { title: 'x', diff: sample('clean-change').diff });
    assert.equal((await call('POST', '/api/design-docs', { title: 'only a title here' })).status, 400);
    const full = { title: 'Queue reminders', context: 'Inline sending is slow.', decision: 'Use a worker queue.', alternatives: 'Inline with timeout.', consequences: 'We run a worker.', reviewId: r.id };
    const d = await call('POST', '/api/design-docs', full);
    assert.equal(d.status, 201);
    assert.equal((await call('GET', `/api/reviews/${r.id}`)).body.designDocIds[0], d.body.id);
    assert.equal((await call('POST', `/api/design-docs/${d.body.id}/accept`)).body.status, 'accepted');
  });
});

test('malformed JSON is a 400, not a 500', async () => {
  const server = createApp({ webRoot: '/nonexistent' }).listen(0);
  const r = await fetch(`http://127.0.0.1:${server.address().port}/api/reviews`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: '{bad' });
  server.close();
  assert.equal(r.status, 400);
});
