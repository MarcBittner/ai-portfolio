import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { app } from '../src/server.js';

let server;
let base;
before(async () => {
  server = app().listen(0);
  await new Promise((r) => server.once('listening', r));
  base = `http://127.0.0.1:${server.address().port}`;
});
after(() => server.close());

function visitor() {
  let cookie = '';
  return async (path, body, raw) => {
    const res = await fetch(base + path, {
      method: body === undefined ? 'GET' : 'POST',
      headers: { cookie, ...(body === undefined ? {} : { 'content-type': 'application/json' }) },
      body: raw ?? (body === undefined ? undefined : JSON.stringify(body)),
    });
    cookie = res.headers.get('set-cookie')?.split(';')[0] ?? cookie;
    return { status: res.status, headers: res.headers, text: await res.text() };
  };
}

test('the whole evening over HTTP, and the note follows the run', async () => {
  const me = visitor();
  const first = JSON.parse((await me('/api/run', {})).text);
  assert.match(first.note, /balance checks from 420 addresses/);
  const second = JSON.parse((await me('/api/run', { rules: { range: { on: true, limit: 20, count: 'wrong', stops: 'guests' } } })).text);
  assert.equal(second.runs.length, 2);
  assert.ok(second.note.includes(`stopped ${second.runs[1].bot.blocked.toLocaleString('en-US')} of them`));
  assert.equal((await me('/api/proof')).status, 409);
  await me('/api/deletion', {});
  for (let i = 0; i < 3; i++) await me('/api/deletion/round', {});
  const paper = await me('/api/proof');
  assert.equal(paper.status, 200);
  assert.equal(paper.headers.get('cache-control'), 'private, no-store');
  assert.match(JSON.parse((await me('/api/contract', { change: 'price-object' })).text).note, /I held back/);
});

test('two visitors do not see each other', async () => {
  const a = visitor();
  const b = visitor();
  await a('/api/run', {});
  await a('/api/deletion', {});
  const seen = JSON.parse((await b('/api/start')).text);
  assert.equal(seen.runs.length, 0);
  assert.equal(seen.deletion, null);
});

test('bad input is refused plainly', async () => {
  const me = visitor();
  assert.equal((await me('/api/run', { rules: { device: { limit: -1 } } })).status, 400);
  assert.equal((await me('/api/run', {}, '{nope')).status, 400);
  assert.equal((await me('/api/run', {}, `"${'x'.repeat(9000)}"`)).status, 400);
  assert.equal((await me('/api/contract', { change: '__proto__' })).status, 400);
  assert.equal((await me('/constructor')).status, 404);
});
