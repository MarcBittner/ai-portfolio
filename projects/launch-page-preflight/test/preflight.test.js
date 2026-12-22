import { test } from 'node:test';
import assert from 'node:assert/strict';
import { seed } from '../lib/data.js';
import { runChecks, setTarget, contrast } from '../lib/checks.js';
import { testLead } from '../lib/crm.js';
import { renderPage } from '../lib/components.js';
import { suggest } from '../lib/ai.js';
import { app } from '../server.js';

const launch = () => seed()[0];
const failing = (p) => runChecks(p).filter((c) => !c.ok).map((c) => c.id).sort();

test('the sample launch page fails exactly the planted checks', () => {
  assert.deepEqual(failing(launch()), ['alt', 'contrast', 'crm-role', 'description', 'form-event']);
  assert.deepEqual(failing(seed()[1]), []);
});

test('applying every suggested fix clears the page', () => {
  const p = launch();
  for (const c of runChecks(p).filter((x) => !x.ok)) assert.ok(setTarget(p, c.fix.target, c.fix.after));
  assert.deepEqual(failing(p), []);
  assert.equal(testLead(p).ok, true);
});

test('an unmapped field is reported as dropped', () => {
  const r = testLead(launch());
  assert.equal(r.ok, false);
  assert.deepEqual(r.dropped.map((d) => d.field), ['Job role']);
});

test('contrast follows the WCAG formula', () => {
  assert.equal(contrast('#000000', '#ffffff').toFixed(0), '21');
  assert.ok(contrast('#ffffff', '#f59e0b') < 4.5);
});

test('content is escaped and unknown targets are refused', () => {
  const p = launch();
  p.title = '<script>';
  assert.ok(!renderPage(p).includes('<script>'));
  assert.equal(setTarget(p, 'hero.type', 'x'), false);
  assert.equal(setTarget(p, 'cta.style', 'neon'), false);
});

test('a model draft that breaks the rule is replaced by the rule draft', async () => {
  const p = launch();
  const fix = runChecks(p).find((c) => c.id === 'description').fix;
  const reply = (content) => async () => ({ ok: true, json: async () => ({ choices: [{ message: { content } }] }) });
  assert.equal((await suggest(p, fix, { LLM_GATEWAY_URL: 'http://g' }, reply('too short'))).source, 'rule');
  assert.equal((await suggest(p, fix, { LLM_GATEWAY_URL: 'http://g' }, reply('x'.repeat(90)))).source, 'model');
});

test('publish is blocked until checks and a test lead pass', async (t) => {
  const server = app().listen(0);
  t.after(() => server.close());
  const base = `http://127.0.0.1:${server.address().port}`;
  const post = (path, body = {}) => fetch(base + path, { method: 'POST', body: JSON.stringify(body) });
  assert.equal((await fetch(`${base}/health`)).status, 200);
  assert.equal((await post('/api/pages/launch/publish')).status, 409);
  assert.equal((await post('/api/pages/webinar/publish')).status, 409);
  await post('/api/pages/webinar/test-lead');
  assert.equal((await post('/api/pages/webinar/publish')).status, 200);
  assert.equal((await fetch(`${base}/p/webinar`)).status, 200);
});
