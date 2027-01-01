import { afterAll, describe, expect, it, vi } from 'vitest';

vi.stubEnv('FIRST_DELAY_MS', '2');
const { startSystem } = await import('../src/server/system.js');
const system = await startSystem({ queueName: `t-exhausted-${process.pid}` });
afterAll(async () => { await system.close(); });

describe('a long outage', () => {
  it('stops jobs after the last try, and runs them again once the service is back', async () => {
    const { desk } = system;
    const ws = await desk.start();
    await desk.idle(ws);
    await desk.breakChart(ws);
    await expect.poll(async () => (await desk.state(ws)).counts.stopped, { timeout: 10_000 }).toBe(5);
    let s = await desk.state(ws);
    expect(s.queue.jobs.filter((j) => j.tries === 8 && j.error === 'Chart service answered 503')).toHaveLength(3);
    await desk.restoreChart(ws);
    await desk.idle(ws);
    s = await desk.state(ws);
    expect(s.counts).toMatchObject({ received: 43, filed: 38, stopped: 2, visits: 19 });
  }, 20_000);
});
