import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest';
import { randomBytes } from 'node:crypto';
import type { AddressInfo } from 'node:net';
import { buildApp } from '../src/server/app.js';
import { startSystem, type System } from '../src/server/system.js';

// 8 visitors x 40 messages at 60 ms each takes longer than any one request may wait.
const real = globalThis.fetch;
let system: System;
let base: string;
let close: () => void;
beforeAll(async () => {
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    if (String(url).endsWith('/file')) await new Promise((done) => setTimeout(done, 60));
    return real(url, init);
  });
  system = await startSystem({ queueName: `t-busy-${process.pid}` });
  const server = buildApp(system).listen(0);
  await new Promise((done) => server.once('listening', done));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  close = () => server.close();
});
afterAll(async () => { close(); await system.close(); vi.unstubAllGlobals(); });

describe('eight visitors at once on slow workers', () => {
  it('gives every one a full desk, one desk each, in turns', async () => {
    const visits = Array.from({ length: 8 }, () => randomBytes(16).toString('hex'));
    const ask = async (visit: string) => {
      const answer = await real(`${base}/api/start`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ visit }) });
      expect([200, 202]).toContain(answer.status);
      return (await answer.json()) as { visit: string; working: boolean; done: number };
    };
    let all = await Promise.all([...visits, ...visits].map(ask));
    expect(all.map((a) => a.visit)).toEqual([...visits, ...visits]);
    let shared = false;
    await expect.poll(async () => {
      all = await Promise.all(visits.map(ask));
      const done = all.map((a) => (a.working ? a.done : 40));
      if (Math.max(...done) < 40 && Math.min(...done) > 0) shared = Math.max(...done) - Math.min(...done) <= 10;
      return all.filter((a) => a.working).length;
    }, { timeout: 90_000, interval: 500 }).toBe(0);
    expect(shared).toBe(true);
    for (const visit of visits) {
      const s = await system.desk.state(visit);
      expect(s.counts).toMatchObject({ received: 40, filed: 35, held: 3, stopped: 2 });
      expect(s.messages.every((m) => m.deliveries === 1)).toBe(true);
    }
  }, 120_000);
});
