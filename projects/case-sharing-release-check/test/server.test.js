import { test } from 'node:test';
import assert from 'node:assert/strict';
import { makeServer } from '../src/server/server.js';

test('api answers and refuses bad input', async () => {
  const server = makeServer().listen(0);
  const base = `http://127.0.0.1:${server.address().port}`;
  const post = (body) => fetch(`${base}/api/check`, { method: 'POST', body });
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    assert.equal((await post(JSON.stringify({ changeId: 'WI-219' }))).status, 200);
    assert.equal((await post('not json')).status, 422);
    assert.equal((await post(JSON.stringify({ changeId: 'nope' }))).status, 404);
    assert.equal((await fetch(`${base}/api/access?user=x&case=y`)).status, 404);
    assert.equal((await fetch(`${base}/constructor`)).status, 404);
  } finally {
    server.close();
  }
});
