import { spawn } from 'node:child_process';
import type { ChildProcess } from 'node:child_process';
import { createServer } from 'node:net';
import type { AddressInfo } from 'node:net';
import { FIRST_VERSION, SAFE_VERSION } from 'gift-flow';
import type { Guards } from 'gift-flow';
import { afterAll, beforeAll, describe, expect, test } from 'vitest';

// The built API as its own process, with PostgreSQL, HTTP and separate worker processes.

let api: ChildProcess;
let base: string;

beforeAll(async () => {
  const port = await new Promise<number>((resolve) => {
    const s = createServer().listen(0, '127.0.0.1', () => {
      const { port } = s.address() as AddressInfo;
      s.close(() => resolve(port));
    });
  });
  base = `http://127.0.0.1:${port}`;
  api = spawn(process.execPath, ['apps/api/dist/main.js'], { env: { ...process.env, API_PORT: String(port), UNWATCHED_MS: '3000' }, stdio: 'inherit' });
  for (let i = 0; i < 300; i++) {
    if (await fetch(`${base}/health`).then((r) => r.ok, () => false)) return;
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error('The API did not start.');
});
afterAll(() => void api.kill());

class Visitor {
  private cookie = '';
  async ask(method: string, path: string, body?: unknown): Promise<{ status: number; data: any }> {
    const r = await fetch(`${base}/api/${path}`, {
      method,
      headers: { 'content-type': 'application/json', cookie: this.cookie },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
    const set = r.headers.get('set-cookie');
    if (set) this.cookie = set.split(';')[0]!;
    return { status: r.status, data: await r.json() };
  }
  async follow(path: string, guards: Guards) {
    const { data } = await this.ask('POST', path, { guards });
    await expect.poll(async () => (await this.ask('GET', `tasks/${data.id}`)).data.state, { timeout: 55_000, interval: 200 }).toBe('done');
    return (await this.ask('GET', `tasks/${data.id}`)).data.result;
  }
}
const RETURNED = 'handover/payout returned: refused later [cash]';

describe('a separate process killed with SIGKILL, over HTTP', () => {
  test.each([
    ['first version', FIRST_VERSION, 200_000],
    ['safe version', SAFE_VERSION, 100_000],
  ])('%s ends like the abandoned worker', async (_name, guards, atBrokerage) => {
    const r = await new Visitor().follow('kill', guards);
    expect(r.theirs).toBe(atBrokerage);
    expect(r.ours).toBe(100_000);
    expect(r.abandoned).toEqual({ theirs: r.theirs, ours: r.ours });
    expect(r.steps.some((s: { text: string }) => s.text === 'Worker 1 is gone. Signal: SIGKILL')).toBe(true);
    expect(new Set(r.steps.map((s: { pid: number | null }) => s.pid).filter(Boolean)).size).toBe(2);
    expect(r.killToFinishedMs).toBeGreaterThan(0);
    const at = (text: string) => r.steps.findLastIndex((s: { text: string }) => s.text.includes(text));
    expect(at('The brokerage sends its message')).toBeGreaterThan(at('Worker 2: saves: write the answer down'));
  });
});

describe('two visitors at once', () => {
  test('do not see, answer or remove each other’s rows', async () => {
    const [ann, bo] = [new Visitor(), new Visitor()];
    const [a, b] = await Promise.all([ann, bo].map((v) => v.ask('POST', 'replays', { guards: SAFE_VERSION, caseId: RETURNED })));
    expect([a!.status, b!.status]).toEqual([200, 200]);
    const mine = (await ann.ask('GET', 'questions')).data;
    expect(mine).toHaveLength(1);
    expect(mine[0].runId).toBe(a!.data.runId);
    expect((await bo.ask('GET', `runs/${a!.data.runId}`)).status).toBe(404);
    const answer = { runId: a!.data.runId, key: mine[0].key, action: 'corrected' };
    expect((await bo.ask('POST', 'answers', answer)).status).toBe(404);

    expect((await bo.ask('POST', 'reset')).data).toEqual({ removedRuns: 1 });
    expect((await bo.ask('GET', 'questions')).data).toEqual([]);
    expect((await ann.ask('GET', 'questions')).data).toHaveLength(1);

    const done = await ann.ask('POST', 'answers', answer);
    expect(done.data.verdict).toBe('fine');
    const { entries } = (await ann.ask('GET', `runs/${done.data.runId}`)).data;
    expect(entries.reduce((n: number, e: { cents: number }) => n + e.cents, 0)).toBe(0);
    expect(entries.filter((e: { reverses: string | null }) => e.reverses)).toHaveLength(2);
  });
  test('stand in line, and only one runs all pairs', async () => {
    const [ann, bo] = [new Visitor(), new Visitor()];
    const first = (await ann.ask('POST', 'pairs', { guards: SAFE_VERSION })).data;
    const second = (await bo.ask('POST', 'pairs', { guards: SAFE_VERSION })).data;
    expect(second).toMatchObject({ state: 'waiting', place: 1 });
    expect((await bo.ask('GET', `tasks/${first.id}`)).status).toBe(404);
    expect((await ann.ask('DELETE', `tasks/${first.id}`)).data.state).toBe('stopped');
    await expect.poll(async () => (await bo.ask('GET', `tasks/${second.id}`)).data.state, { timeout: 20_000 }).toBe('running');
    await bo.ask('DELETE', `tasks/${second.id}`);
  });
});

test('a run that nobody watches any more is stopped, so it does not slow down the next visitor', async () => {
  const v = new Visitor();
  const { data } = await v.ask('POST', 'pairs', { guards: SAFE_VERSION });
  await new Promise((r) => setTimeout(r, 5000));
  expect((await v.ask('GET', `tasks/${data.id}`)).data.state).toBe('stopped');
});

test('a combination that was already run is there at once, with the time of its run, and can be run again', async () => {
  const [ann, bo] = [new Visitor(), new Visitor()];
  await expect.poll(async () => (await ann.ask('GET', 'state')).data.ready, { timeout: 55_000, interval: 500 }).toBe(true);
  const known = (await bo.ask('GET', 'state')).data.safe;
  const { data } = await bo.ask('POST', 'map', { guards: SAFE_VERSION });
  expect(data).toMatchObject({ state: 'done', result: { ranAt: known.ranAt, wrong: 0, total: known.total } });
  expect((await ann.ask('POST', 'map', { guards: SAFE_VERSION, again: true })).data.state).not.toBe('done');
});

test('wrong input is refused with 422, never with 502 or 504', async () => {
  const v = new Visitor();
  expect((await v.ask('POST', 'map', { guards: { writeFirst: true } })).status).toBe(422);
  expect((await v.ask('POST', 'replays', { guards: SAFE_VERSION, caseId: 'nonsense' })).status).toBe(422);
  expect((await v.ask('POST', 'replays', { guards: SAFE_VERSION, caseId: 'no break [elsewhere]' })).status).toBe(422);
});

test('the first screen gets its counts and the text of the real tool from runs made at start', async () => {
  const v = new Visitor();
  await expect.poll(async () => (await v.ask('GET', 'state')).data.ready, { timeout: 55_000, interval: 500 }).toBe(true);
  const { data } = await v.ask('GET', 'state');
  expect(data.first.wrong).toBeGreaterThan(0);
  expect(data.safe.wrong).toBe(0);
  expect(data.first.cells.flatMap((c: { cases: unknown[] }) => c.cases)).toHaveLength(data.first.total);
  expect(data.agentText).toContain('their list shows 2,000.00, our records show 1,000.00');
});
