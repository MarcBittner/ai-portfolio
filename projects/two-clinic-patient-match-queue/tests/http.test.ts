import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import type { AddressInfo } from 'node:net';
import { buildApp } from '../src/server/app.js';
import { startSystem, type System } from '../src/server/system.js';

let system: System;
let base: string;
let close: () => void;
beforeAll(async () => {
  system = await startSystem({ queueName: `t-http-${process.pid}` });
  const server = buildApp(system).listen(0);
  await new Promise((done) => server.once('listening', done));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  close = () => server.close();
});
afterAll(async () => { close(); await system.close(); });

describe('the API', () => {
  const post = (path: string, visit: string, body: unknown = {}) =>
    fetch(base + path, { method: 'POST', headers: { 'content-type': 'application/json', 'x-visit': visit }, body: JSON.stringify(body) });

  it('runs one visit end to end and refuses what it should', async () => {
    expect((await fetch(`${base}/health`)).status).toBe(200);
    const visit = 'a'.repeat(32);
    await expect.poll(async () => (await post('/api/start', '', { visit })).status, { timeout: 20_000 }).toBe(200);
    const state = (await (await fetch(`${base}/api/state`, { headers: { 'x-visit': visit } })).json()) as any;
    expect(state.counts.filed).toBe(35);
    expect((await post('/api/answer', visit, { ref: state.case.ref, answer: 'maybe' })).status).toBe(422);
    expect((await post('/api/answer', visit, { ref: state.case.ref, answer: 'not_same' })).status).toBe(200);
    expect((await post('/api/answer', visit, { ref: state.case.ref, answer: 'same' })).status).toBe(409);
    expect((await post('/api/loosened', visit, { rule: 'anything' })).status).toBe(422);
    expect((await post('/api/resend', '0'.repeat(32))).status).toBe(404);
    expect((await post('/api/resend', "' or 1=1")).status).toBe(404);
    const broken = await fetch(`${base}/api/answer`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: '{' });
    expect(broken.status).toBe(400);
  });
});
