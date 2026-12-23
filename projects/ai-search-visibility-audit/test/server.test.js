import test from 'node:test';
import assert from 'node:assert/strict';
import { app } from '../src/server.js';

test('page, health, audit and bad input over HTTP', async (t) => {
  const server = app().listen(0, '127.0.0.1');
  await new Promise((done) => server.once('listening', done));
  t.after(() => server.close());
  const url = `http://127.0.0.1:${server.address().port}`;
  const post = (path, body) => fetch(url + path, { method: 'POST', body });

  assert.equal((await fetch(`${url}/health`)).status, 200);
  assert.match(await (await fetch(url)).text(), /AI search visibility audit/);
  assert.equal((await (await post('/api/audit', '{}')).json()).summary.questions, 14);
  assert.equal((await post('/api/audit', 'nope')).status, 400);
  assert.equal((await post('/api/audit', 'null')).status, 400);
  assert.equal((await post('/api/audit', JSON.stringify({ robots: 'x'.repeat(30000) }))).status, 400);
  assert.equal((await post('/api/brief', '{"id":"zz"}')).status, 404);
  assert.equal((await fetch(`${url}/constructor`)).status, 404);
  assert.equal((await fetch(`${url}/../src/data.js`)).status, 404);
});
