import type { AddressInfo } from 'node:net';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { server } from '../src/server.js';

const app = server();
let base = '';
beforeAll(async () => {
  await new Promise<void>((done) => app.listen(0, done));
  base = `http://127.0.0.1:${(app.address() as AddressInfo).port}`;
});
afterAll(() => void app.close());

const post = (path: string, body: unknown, workspace = 'workspace-a') =>
  fetch(base + path, { method: 'POST', headers: { 'x-workspace': workspace }, body: JSON.stringify(body) });

describe('http', () => {
  it('answers health and refuses an unsigned webhook', async () => {
    expect((await fetch(`${base}/health`)).status).toBe(200);
    expect((await post('/api/webhooks', { id: 'a' })).status).toBe(422);
  });

  it('applies only the preview that was shown, once', async () => {
    const state = await (await post('/api/draft', { request: 'Set the grace period to 60 days' })).json();
    expect((await post('/api/apply', { id: 'other' })).status).toBe(409);
    expect((await post('/api/apply', { id: state.draft.id })).status).toBe(200);
    expect((await post('/api/apply', { id: state.draft.id })).status).toBe(409);
  });

  it('keeps visitors apart and bounds the body', async () => {
    await post('/api/traffic', {}, 'workspace-b');
    const other = await (await fetch(`${base}/api/state`, { headers: { 'x-workspace': 'workspace-c' } })).json();
    expect(other.log).toHaveLength(0);
    expect((await post('/api/draft', { request: 'x'.repeat(5000) })).status).toBe(413);
  });
});
